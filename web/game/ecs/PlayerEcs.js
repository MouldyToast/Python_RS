import {listHasPlayer} from "../../rs/cs2/SocialSort.js";
import {clampPlane} from "../utils/PlaneUtil.js";
import {glideOffset} from "./RenderGlide.js";

export function getLevel(player) {
    return clampPlane(player?.level);
}

// Forced-movement offsets are relative to the synced tile and timed in 20 ms cycles.
const CLIENT_CYCLE_MS = 20;

export function getOverheadChat(player, cycle) {
    const chat = player?.overheadChat;
    return chat && cycle < chat.endCycle ? chat : undefined;
}

export function stampPlayerUpdate(position, receivedAt, previous) {
    if (position.forcedMovement) position.forcedMovement.receivedAt = receivedAt;
    if (position.action) position.action.receivedAt = receivedAt;
    if (previous?.overheadChat && previous.serverId === position.serverId &&
        previous.allocation === position.allocation) {
        const chat = getOverheadChat(previous, Math.floor(receivedAt / CLIENT_CYCLE_MS));
        if (chat) position.overheadChat = chat;
    }
    return position;
}

// Client.inTutorialIsland is set by the viewport for these two chat exclusion areas.
export function suppressPublicChat(local) {
    if (!local || local.onWorldEntity) return false;
    const {x, z} = local;
    return (x >= 3053 && x <= 3156 && z >= 3056 && z <= 3136 && !(x >= 3139 && z <= 3062)) ||
        (x >= 3072 && x <= 3118 && z >= 9492 && z <= 9535);
}

export function visibleOverheadChat(player, cycle, client) {
    const chat = getOverheadChat(player, cycle);
    if (!chat || chat.filtered || player.isHidden) return;
    const mode = client.cs2Vm?.publicChatMode ?? 0;
    if (mode === 4 || (!chat.autoChat && (mode === 0 || mode === 3 ||
        (mode === 1 && listHasPlayer(client.chatContacts?.friendList, player.name))))) return chat;
}

export function applyOverheadChat(player, message, text, receivedAt, filter) {
    if (!player || player.serverId !== message.serverId || player.allocation !== message.allocation) return;
    player.overheadChat = {
        text, colorId: message.colorId, effectId: message.effectId, pattern: message.pattern,
        endCycle: Math.floor(receivedAt / CLIENT_CYCLE_MS) + 150,
    };
    if (filter && !text.toLowerCase().includes(filter)) player.overheadChat.filtered = true;
    if (message.autoChat) player.overheadChat.autoChat = true;
}

export function startForcedMovement(previousPosition, snapshot, now) {
    const move = snapshot.forcedMovement;
    const decodedAt = move.receivedAt ?? now;
    const start = decodedAt + move.startCycle * CLIENT_CYCLE_MS;
    const end = decodedAt + move.endCycle * CLIENT_CYCLE_MS;
    if (now > end) return undefined;
    const from = { x: snapshot.x + move.startDeltaX, z: snapshot.z + move.startDeltaZ };
    return {
        id: move.id, start, end, from, direction: move.direction & 2047,
        approachFrom: previousPosition ?? from, decodedAt: now,
        target: { x: snapshot.x + move.endDeltaX, z: snapshot.z + move.endDeltaZ },
        heading: -(move.direction & 2047) * Math.PI / 1024,
    };
}

export function isForcedMovementActive(actor, now) {
    return actor.forcedMove !== undefined && now <= actor.forcedMove.end;
}

export function forcedMovementPosition(move, now) {
    const approaching = now < move.start;
    const from = approaching ? move.approachFrom : move.from;
    const to = approaching ? move.from : move.target;
    const start = approaching ? move.decodedAt : move.start;
    const end = approaching ? move.start : move.end;
    if (now >= end) return to;
    const t = Math.max(0, (now - start) / (end - start));
    return { x: from.x + (to.x - from.x) * t, z: from.z + (to.z - from.z) * t };
}

export function movementOrientation(x, z, targetX, targetZ, fallback) {
    if (x < targetX) return z < targetZ ? 1280 : z > targetZ ? 1792 : 1536;
    if (x > targetX) return z < targetZ ? 768 : z > targetZ ? 256 : 512;
    return z < targetZ ? 1024 : z > targetZ ? 0 : fallback;
}

const MAX_INTERP_QUEUE = 32;
export const DEFAULT_PLAYER_ANIM = [808, 823, 819, 820, 821, 822, 824];

export function createPlayerPath(tile, rotation, now) {
    const x = Math.round(tile.x * 128) + 64;
    const z = Math.round(tile.z * 128) + 64;
    return {
        x, z, fromX: x, fromZ: z, rotation, targetRot: rotation, lastCycleAt: now,
        target: {x, z}, active: false, queue: [], movementDelayCounter: 0, rotationCounter: 0,
        movementSequence: undefined, stepSpeed: 0, completedSteps: 0,
    };
}

export function clearServerQueue(path) {
    path.queue.length = 0;
    path.target = {x: path.x, z: path.z};
    path.active = false;
}

export function trimQueuedStepsAfter(path, {x, z}) {
    if (path.target.x === x && path.target.z === z) {
        path.queue.length = 0;
        return true;
    }
    const index = path.queue.findIndex(step => step.x === x && step.z === z);
    if (index === -1) return false;
    path.queue.length = index + 1;
    return true;
}

export function setServerPos(path, target, traversal) {
    if (path.queue.length >= MAX_INTERP_QUEUE) return false;
    path.queue.push({...target, traversal});
    return true;
}

export function getPlayerPosition(player, now, fraction = player.renderState?.fraction ?? (now - player.path.lastCycleAt) / CLIENT_CYCLE_MS) {
    const {x, z, fromX, fromZ} = player.path;
    return {x: (x + glideOffset(fromX, x, fraction) - 64) / 128,
        z: (z + glideOffset(fromZ, z, fraction) - 64) / 128};
}

export function isPlayerMoving(player) {
    return player.path.active || player.path.queue.length > 0;
}

function selectMovementSequence(player, orientation, speed) {
    const anim = player.anim ?? DEFAULT_PLAYER_ANIM;
    let yaw = (orientation - player.path.rotation) & 2047;
    if (yaw > 1024) yaw -= 2048;
    const slot = Math.abs(yaw) <= 256 ? 2 : yaw > 0 && yaw < 768 ? 5 : yaw >= -768 && yaw < 0 ? 4 : 3;
    const walk = anim[slot] >= 0 ? anim[slot] : anim[2];
    if (speed >= 8) {
        // TSPS selects the run variant by matching the walk sequence ID.
        const run = walk === anim[2] ? anim[6] :
            walk === anim[3] ? player.runBack : walk === anim[4] ? player.runLeft : player.runRight;
        if (run >= 0) return run;
    } else if (speed <= 2) {
        const crawl = walk === anim[2] ? player.crawl :
            walk === anim[3] ? player.crawlBack : walk === anim[4] ? player.crawlLeft : player.crawlRight;
        if (crawl >= 0) return crawl;
    }
    return walk >= 0 ? walk : anim[0];
}

function advancePath(player, blocked) {
    const path = player.path;
    if (!path.active && path.queue.length) {
        path.target = path.queue.shift();
        path.active = true;
    }
    if (!path.active) {
        path.movementDelayCounter = 0;
        return;
    }
    if (blocked) {
        path.movementDelayCounter = Math.min(255, path.movementDelayCounter + 1);
        return;
    }
    const {x, z, traversal} = path.target;
    const dx = x - path.x, dz = z - path.z;
    if (Math.abs(dx) > 256 || Math.abs(dz) > 256) {
        path.x = path.fromX = x;
        path.z = path.fromZ = z;
        path.active = false;
        return;
    }
    const orientation = movementOrientation(path.x, path.z, x, z, path.targetRot);
    const interacting = player.interactionIndex >= 0;
    if (!interacting) path.targetRot = orientation;
    const length = 1 + path.queue.length;
    let speed = !interacting && path.rotation !== orientation && (player.turnSpeed ?? 32) !== 0 ? 2 : 4;
    if (length > 2) speed = 6;
    if (length > 3) speed = 8;
    if (length > 1 && path.movementDelayCounter > 0) {
        speed = 8;
        path.movementDelayCounter--;
    }
    if (traversal === 2) speed <<= 1;
    if (traversal === 0) speed >>= 1;
    path.stepSpeed = speed;
    path.movementSequence = selectMovementSequence(player, orientation, speed);
    path.x += Math.sign(dx) * Math.min(speed, Math.abs(dx));
    path.z += Math.sign(dz) * Math.min(speed, Math.abs(dz));
    path.active = path.x !== x || path.z !== z;
    if (!path.active) path.completedSteps++;
}

function advanceForcedMovement(path, move, now, action) {
    const cycle = Math.floor(now / CLIENT_CYCLE_MS);
    const start = Math.floor(move.start / CLIENT_CYCLE_MS);
    const end = Math.floor(move.end / CLIENT_CYCLE_MS);
    path.movementDelayCounter = 0;
    path.targetRot = move.direction;
    const fromX = move.from.x * 128 + 64, fromZ = move.from.z * 128 + 64;
    if (cycle <= start) {
        const remaining = Math.max(1, start - cycle);
        path.x += Math.trunc((fromX - path.x) / remaining);
        path.z += Math.trunc((fromZ - path.z) / remaining);
        return;
    }
    const elapsed = cycle - start, duration = end - start;
    if (cycle === end || !action || action.delay || action.sequence.skeletalDuration > 0 ||
        action.cycle + 1 > (action.sequence.frameLengths?.[action.frame] ?? 0)) {
        const toX = move.target.x * 128 + 64, toZ = move.target.z * 128 + 64;
        path.x = Math.trunc((elapsed * toX + (duration - elapsed) * fromX) / duration);
        path.z = Math.trunc((elapsed * toZ + (duration - elapsed) * fromZ) / duration);
    }
    path.rotation = move.direction;
}

export function updateClient(player, now, action) {
    const path = player.path;
    const anim = player.anim ?? DEFAULT_PLAYER_ANIM;
    path.fromX = path.x;
    path.fromZ = path.z;
    path.lastCycleAt = now;
    path.stepSpeed = 0;
    path.movementSequence = anim[0];

    if (isForcedMovementActive(player, now)) {
        advanceForcedMovement(path, player.forcedMove, now, action);
    } else {
        player.forcedMove = undefined;
        advancePath(player, action?.blocksMovement);
    }
    if (path.interactionOrientation !== undefined) path.targetRot = path.interactionOrientation;
    if (player.pendingFaceDir !== undefined && (!isPlayerMoving(player) || path.movementDelayCounter > 0)) {
        path.targetRot = player.pendingFaceDir;
        player.pendingFaceDir = undefined;
    }
    const delta = (path.targetRot - path.rotation) & 2047;
    if (!delta) {
        path.rotationCounter = 0;
        return;
    }
    path.rotationCounter++;
    const left = delta > 1024;
    const turnSpeed = player.turnSpeed ?? 32;
    const remaining = left ? 2048 - delta : delta;
    const turn = Math.min(remaining, turnSpeed);
    path.rotation = (path.rotation + (left ? -turn : turn)) & 2047;
    if (turnSpeed > 0 && path.movementSequence === anim[0] &&
        (path.rotationCounter > 25 || remaining >= turnSpeed)) {
        path.movementSequence = anim[1] >= 0 ? anim[1] : anim[2];
    }
}
