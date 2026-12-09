import { npcStepSpeed } from "./game/movement/NpcMovementSync.js";
import { buildRunPath, runCornerWaypoint, runPathHeading, runPathPosition } from "./game/movement/PlayerMovementSync.js";
import { glideOffset } from "./game/ecs/RenderGlide.js";
import { forcedMovementPosition, isForcedMovementActive, startForcedMovement } from "./game/ecs/PlayerEcs.js";

// A movement update describes a completed 600 ms server tick.
const STEP_DURATION_MS = 600;
// Keep some of the confirmed step in reserve for a late tick or render frame.
// The next update still starts from the visible position; motion never predicts a tile.
const MOVEMENT_JITTER_MARGIN_MS = 120;
// TSPS uses 32 of 2048 yaw units per 20 ms client cycle.
const TURN_RATE = Math.PI * 2 / (2048 * 20);
const NPC_DIRECTION_HEADINGS = [-3, 4, 3, -2, 2, -1, 0, 1].map(direction => direction * Math.PI / 4);

export function actorPosition(actor, now) {
    if (actor.path) {
        const p = actor.path;
        const fraction = Math.min(1, Math.max(0, now / 20 - actor.rotationCycle));
        const center = (actor.size ?? 1) * 64;
        return { x: (p.x + glideOffset(p.fromX, p.x, fraction) - center) / 128,
            z: (p.z + glideOffset(p.fromZ, p.z, fraction) - center) / 128 };
    }
    if (actor.forcedMove) return forcedMovementPosition(actor.forcedMove, now);
    if (!actor.from || now >= actor.ends) return actor;
    if (actor.runPath) return runPathPosition(actor, now);
    const progress = Math.max(0, (now - actor.started) / (actor.ends - actor.started));
    return {
        x: actor.from.x + (actor.x - actor.from.x) * progress,
        z: actor.from.z + (actor.z - actor.from.z) * progress,
    };
}

export function actorHeading(actor, now) {
    if (isForcedMovementActive(actor, now)) return actor.forcedMove.heading;
    if (actor.rotationCycle !== undefined) return -actor.rotation * Math.PI / 1024;
    if (!actor.turn || now >= actor.turnEnds) return actor.heading;
    const progress = Math.max(0, (now - actor.turnStarted) / (actor.turnEnds - actor.turnStarted));
    return actor.turnFrom + actor.turn * progress;
}

function turnActor(previous, desired, now, speed) {
    const turnFrom = actorHeading(previous, now);
    const heading = speed > 0 ? desired : turnFrom;
    const difference = heading - turnFrom;
    const turn = Math.atan2(Math.sin(difference), Math.cos(difference));
    const duration = speed > 0
        ? Math.abs(turn) / (TURN_RATE * speed) : 0;
    return { heading, turnFrom, turn, turnStarted: now, turnEnds: now + duration };
}

function updateAppearance(previous, { equipment, design, npcTransformationId, headIconPrayer, anim, action }) {
    if (previous.equipment === equipment && previous.design === design &&
        previous.npcTransformationId === npcTransformationId && previous.headIconPrayer === headIconPrayer &&
        previous.action?.stamp === action?.stamp &&
        (previous.anim === anim || (anim && previous.anim?.length === anim.length &&
            anim.every((sequence, index) => sequence === previous.anim[index])))) return previous;
    return { ...previous, equipment, design, npcTransformationId, headIconPrayer, anim, action };
}

// PlayerSyncManager applies an idle face direction immediately and queues a moving one.
export function movePlayer(previous, next, now) {
    const waypoint = runCornerWaypoint(previous, next);
    const actor = moveActor(previous, waypoint ? { ...next, gait: "run" } : next, now);
    if (!previous || previous.level !== next.level) {
        actor.heading = -(next.orientation ?? 0) * Math.PI / 1024;
        return actor;
    }
    const pendingFaceDir = next.faceDirStamp !== previous.faceDirStamp ? next.faceDir : previous.pendingFaceDir;
    if (actor === previous && actor.faceNpc === next.faceNpc && actor.faceDirStamp === next.faceDirStamp &&
        actor.combatTargetPlayerIndex === next.combatTargetPlayerIndex) return actor;
    const moved = actor.x !== previous.x || actor.z !== previous.z;
    const runPath = moved && actor.from ? buildRunPath(previous, actor, waypoint, now) : actor.runPath;
    const player = { ...actor, runPath, combatTargetPlayerIndex: next.combatTargetPlayerIndex,
        faceNpc: next.faceNpc, faceDirStamp: next.faceDirStamp, pendingFaceDir };
    if (moved && runPath) {
        player.moveHeading = runPathHeading(player, now);
        Object.assign(player, turnActor(previous, player.moveHeading, now, player.turnSpeed ?? 32));
    }
    return player;
}

// PlayerMovementSync and PlayerEcs sample the interaction target each client cycle.
export function updateInteractionRotation(player, npcs, now) {
    if (isForcedMovementActive(player, now)) return;
    const cycle = Math.floor(now / 20);
    if (player.facingCycle === cycle) return;
    player.facingCycle = cycle;
    const target = npcs.get(player.faceNpc);
    const routeHeading = player.runPath && now < player.ends ? runPathHeading(player, now) : undefined;
    if (routeHeading !== undefined) player.moveHeading = routeHeading;
    let desired;
    if (target && target.level === player.level) {
        const from = actorPosition(player, now), to = actorPosition(target, now);
        const center = ((target.size ?? 1) - 1) * 64;
        const dx = Math.trunc(from.x * 128) - Math.trunc(to.x * 128 + center);
        const dz = Math.trunc(from.z * 128) - Math.trunc(to.z * 128 + center);
        if (dx || dz) desired = Math.trunc(Math.atan2(dx, dz) * 1024 / Math.PI) & 2047;
    }
    if (player.pendingFaceDir !== undefined && now >= player.ends) {
        desired = player.pendingFaceDir;
        player.pendingFaceDir = undefined;
    }
    if (desired === undefined) {
        if (!target && routeHeading !== undefined && routeHeading !== player.heading) {
            Object.assign(player, turnActor(player, routeHeading, now, player.turnSpeed ?? 32));
        }
        return;
    }
    const heading = -desired * Math.PI / 1024;
    if (heading === player.heading) return;
    Object.assign(player, turnActor(player, heading, now, 32));
}

export function moveActor(previous, next, now) {
    if (next.forcedMovement) {
        if (previous?.forcedMove?.id === next.forcedMovement.id) {
            return updateAppearance(previous, next);
        }
        const approach = previous?.level === next.level ? actorPosition(previous, now) : undefined;
        const forcedMove = startForcedMovement(approach, next, now);
        if (forcedMove) {
            return { ...next, forcedMove, heading: forcedMove.heading, ends: forcedMove.end };
        }
    }
    const speed = next.turnSpeed ?? 32;
    if (!previous || previous.level !== next.level) {
        return { ...next, heading: NPC_DIRECTION_HEADINGS[next.direction] ?? 0, ends: now };
    }
    const dx = next.x - previous.x, dz = next.z - previous.z;
    if (next.gait === "teleport") {
        return { ...next, heading: actorHeading(previous, now), ends: now };
    }
    if (!dx && !dz) {
        if (previous.forcedMove && (now > previous.forcedMove.end || !next.forcedMovement)) {
            return { ...next, heading: previous.heading, ends: now };
        }
        return updateAppearance(previous, next);
    }
    const distance = Math.max(Math.abs(dx), Math.abs(dz));
    const gait = next.gait ?? (distance === 2 ? "run" : distance === 1 ? "walk" : "idle");
    if (distance > 2) {
        return { ...next, heading: actorHeading(previous, now), ends: now };
    }

    const moveHeading = Math.atan2(dx, -dz);
    const facing = turnActor(previous, moveHeading, now, speed);
    const gaitSince = previous.gait === gait && now <= previous.ends + 100 ? previous.gaitSince : now;
    return { ...next, gait, gaitSince, moveHeading, ...facing, from: actorPosition(previous, now),
        started: now, ends: now + STEP_DURATION_MS + MOVEMENT_JITTER_MARGIN_MS };
}

export function npcStandingTrack(actor, sequences) {
    const delta = (actor.targetRot - actor.rotation) & 2047;
    const step = actor.turnSpeed ?? 32;
    if (!step || delta < step || delta > 2048 - step) return "idle";
    const turn = delta > 1024 ? "turnLeft" : "turnRight";
    if (sequences.has(turn)) return turn;
    return sequences.has("walk") ? "walk" : "idle";
}

export function npcMovementTrack(actor, sequences) {
    const step = actor.path.queue[0];
    if (step?.rotation === undefined) return sequences.has("walk") ? "walk" : "idle";
    let yaw = (step.rotation - actor.rotation) & 2047;
    if (yaw > 1024) yaw -= 2048;
    let suffix = "Back";
    if (yaw >= -256 && yaw <= 256) suffix = "";
    else if (yaw >= 256 && yaw < 768) suffix = "Right";
    else if (yaw >= -768 && yaw <= -256) suffix = "Left";
    const walk = sequences.has(`walk${suffix}`) ? `walk${suffix}` : "walk";
    const speed = npcStepSpeed(actor, step);
    const name = speed >= 8 ? walk.replace("walk", "run") : speed <= 2 ? walk.replace("walk", "crawl") : walk;
    return sequences.has(name) ? name : sequences.has(walk) ? walk : "idle";
}

export function samplePose(sequence, milliseconds) {
    const loopStart = sequence.loopStart ?? 0;
    let elapsed = Math.max(0, milliseconds);
    const loopDuration = sequence.loopDuration ?? sequence.duration;
    const maxLoops = Math.max(1, sequence.maxLoops ?? Infinity);
    if (loopStart && Number.isFinite(maxLoops)) {
        elapsed %= sequence.duration + (maxLoops - 1) * loopDuration;
    }
    let loops = 0;
    let index = 0;
    if (elapsed >= sequence.duration) {
        elapsed -= sequence.duration;
        loops = 1 + Math.floor(elapsed / loopDuration);
        elapsed %= loopDuration;
        index = loopStart;
    }
    while (elapsed >= sequence.durations[index]) elapsed -= sequence.durations[index++];
    const next = index + 1 < sequence.durations.length ? index + 1 :
        loops + 1 >= maxLoops ? 0 : loopStart;
    const frameDuration = sequence.durations[index];
    return { index, next, blend: elapsed / frameDuration, remaining: frameDuration - elapsed };
}

export function poseIndex(track, frame) {
    return track.poseIndices?.[frame] ?? frame;
}

export function animationTrack(durations, loopStart, maxLoops, buffers) {
    const duration = durations.reduce((sum, length) => sum + length, 0);
    const loopDuration = durations.slice(loopStart).reduce((sum, length) => sum + length, 0);
    return { durations, duration, loopStart, loopDuration, maxLoops, buffers, layouts: [] };
}
