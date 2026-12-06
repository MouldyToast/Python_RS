import { actorPosition } from "../../scene_actor.js";
import { applyPath, stepNpcMovement } from "./NpcMovementSync.js";
import { computeFacingRotation, npcAddedRotation } from "../utils/rotation.js";

export function interpolateRotation(currentRot, targetRot, speed) {
    const delta = (targetRot - currentRot) & 2047;
    if (!delta || speed <= 0) return currentRot;
    const next = (currentRot + (delta >= 1024 ? -speed : speed)) & 2047;
    const remaining = (targetRot - next) & 2047;
    return remaining > 2048 - speed || Math.min(delta, 2048 - delta) <= speed ? targetRot : next;
}

export function moveNpc(previous, next, now) {
    const path = applyPath(previous, next);
    const continuing = previous && path === previous.path;
    if (!continuing) previous = undefined;
    const actor = { ...previous, ...next, path, ends: previous?.ends ?? now };
    if (continuing && next.stepId !== previous.stepId) actor.started = now;
    const angle = next.rotation;
    actor.interactionIndex = next.interactionIndex;
    actor.turnSpeed = next.turnSpeed;
    actor.rotation = previous?.rotation ?? npcAddedRotation(next.turnSpeed, angle);
    actor.targetRot = previous?.targetRot ?? angle;
    actor.rotationCycle = previous?.rotationCycle ?? Math.floor(now / 20);
    actor.heading = -actor.targetRot * Math.PI / 1024;
    return actor;
}

export function updateNpcClient(actor, local, players, npcs, now) {
    const index = actor.interactionIndex;
    const playerId = index - 0x10000;
    const target = index >= 0x10000
        ? (local.serverId === playerId ? local : players.get(playerId))
        : npcs.get(index);
    const cycle = Math.floor(now / 20);
    // With both actors stationary, all remaining cycles have the same target.
    // Stop as soon as the rotation has converged after a suspended frame.
    for (let t = actor.rotationCycle + 1; t <= cycle; t++) {
        const time = t * 20;
        stepNpcMovement(actor, time);
        let desired;
        if (target && target.level === actor.level) {
            const to = actorPosition(target, time);
            const targetCenter = 64 * (target.size ?? 1);
            desired = computeFacingRotation(
                actor.path.x - Math.trunc(to.x * 128 + targetCenter),
                actor.path.z - Math.trunc(to.z * 128 + targetCenter));
        }
        if (desired === undefined && actor.path.queue[0]?.rotation !== undefined && time < actor.ends) {
            desired = actor.path.queue[0].rotation;
        }
        if (desired !== undefined) actor.targetRot = desired;
        actor.rotation = interpolateRotation(actor.rotation, actor.targetRot, actor.turnSpeed);
        if ((actor.rotation === actor.targetRot || !actor.turnSpeed) &&
            actor.path.fromX === actor.path.x && actor.path.fromZ === actor.path.z &&
            time >= actor.ends && time >= (target?.ends ?? 0) && time >= (target?.forcedMove?.end ?? 0)) break;
    }
    actor.rotationCycle = cycle;
    actor.heading = -actor.targetRot * Math.PI / 1024;
}
