import { npcStepSpeed } from "./game/movement/NpcMovementSync.js";
import { glideOffset } from "./game/ecs/RenderGlide.js";
import {
    advancePlayerMovement, forcedMovementPosition, isForcedMovementActive,
    playerHeading, playerMovementPosition, turnPlayer,
} from "./game/ecs/PlayerEcs.js";

export { movePlayer, movePlayer as moveActor } from "./game/movement/PlayerMovementSync.js";

export function actorPosition(actor, now) {
    if (actor.path) {
        const p = actor.path;
        const fraction = Math.min(1, Math.max(0, now / 20 - actor.rotationCycle));
        const center = (actor.size ?? 1) * 64;
        return { x: (p.x + glideOffset(p.fromX, p.x, fraction) - center) / 128,
            z: (p.z + glideOffset(p.fromZ, p.z, fraction) - center) / 128 };
    }
    if (actor.forcedMove) return forcedMovementPosition(actor.forcedMove, now);
    if (actor.playerPath) return playerMovementPosition(actor, now);
    return actor;
}

export function actorHeading(actor, now) {
    if (actor.rotationCycle !== undefined) return -actor.rotation * Math.PI / 1024;
    return playerHeading(actor, now);
}

// PlayerMovementSync and PlayerEcs sample the interaction target each client cycle.
export function updateInteractionRotation(player, npcs, now) {
    advancePlayerMovement(player, now);
    if (isForcedMovementActive(player, now)) return;
    const cycle = Math.floor(now / 20);
    if (player.facingCycle === cycle) return;
    player.facingCycle = cycle;
    const target = npcs.get(player.faceNpc);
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
    if (desired === undefined) return;
    const heading = -desired * Math.PI / 1024;
    if (heading === player.heading) return;
    turnPlayer(player, heading, now);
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
