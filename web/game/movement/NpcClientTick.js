import { advanceSequence, handleServerSequence } from "../ecs/NpcEcs.js";
export { updateNpcClient } from "../ecs/NpcEcs.js";
import { actorPosition, npcMovementTrack, npcStandingTrack } from "../../scene_actor.js";
import { applyPath } from "./NpcMovementSync.js";
import { computeFacingRotation, npcAddedRotation } from "../utils/rotation.js";

export function interpolateRotation(currentRot, targetRot, speed) {
    const delta = (targetRot - currentRot) & 2047;
    if (!delta || speed <= 0) return currentRot;
    const next = (currentRot + (delta >= 1024 ? -speed : speed)) & 2047;
    const remaining = (targetRot - next) & 2047;
    return remaining > 2048 - speed || Math.min(delta, 2048 - delta) <= speed ? targetRot : next;
}

export function moveNpc(previous, next, now) {
    const movementTrack = previous?.spawn === next.spawn ? previous?.movementTrack : undefined;
    const path = applyPath(previous, next);
    const continuing = previous && path === previous.path;
    if (!continuing) previous = undefined;
    const actor = { ...previous, ...next, path, movementTrack, ends: previous?.ends ?? now };
    if (continuing && next.stepId !== previous.stepId) {
        actor.started = now;
        if (actor.sequenceTrack?.type?.priority === 1) actor.sequenceTrack = undefined;
    }
    const cycle = Math.floor(now / 20);
    const start = Math.floor((next.action?.receivedAt ?? now) / 20) - Math.floor(next.action?.age ?? 0);
    if (handleServerSequence(actor, start)) {
        for (let t = start + 1; t <= cycle && actor.sequenceTrack; t++) {
            if (actor.sequenceTrack.delay === 1 && actor.sequenceTrack.pathLength &&
                actor.sequenceTrack.type.precedenceAnimating === 1) break;
            advanceSequence(actor, t);
        }
    }
    const angle = next.rotation;
    actor.interactionIndex = next.interactionIndex;
    actor.turnSpeed = next.turnSpeed;
    actor.rotation = previous?.rotation ?? npcAddedRotation(next.turnSpeed, angle);
    actor.targetRot = previous?.targetRot ?? angle;
    if (continuing && next.readd !== previous.readd) {
        if (next.pathReset !== previous.pathReset) {
            actor.glide = undefined;
            actor.movementDelayCounter = 0;
            actor.ends = now;
            actor.rotation = actor.targetRot;
        }
        if (!actor.turnSpeed) actor.rotation = 0;
    }
    actor.rotationCycle = previous?.rotationCycle ?? Math.floor(now / 20);
    actor.heading = -actor.targetRot * Math.PI / 1024;
    if (!actor.movementTrack) resolveNpcMovementSequence(actor);
    return actor;
}

export function resolveNpcMovementSequence(actor) {
    const set = actor.movementSet;
    if (!set) return;
    const name = !actor.glide && actor.path.queue.length ? npcMovementTrack(actor, set) : npcStandingTrack(actor, set);
    const seqId = set.get(name) ?? -1;
    if (actor.movementTrack?.seqId !== seqId) {
        actor.movementTrack = { seqId, frameIndex: 0, animTick: 0, loopCount: 0 };
    }
    if (seqId >= 0) actor.movementTrack.type ??= actor.seqTypeLoader?.load(seqId);
    actor.movementName = name;
}

export function updateNpcRotation(actor, target, time) {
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
}
