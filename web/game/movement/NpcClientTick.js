import { applyNpcExactMove } from "../sync/NpcExactMove.js";
import { stepExactMove, advanceSequence, handleServerSequence } from "../ecs/NpcEcs.js";
import { stepNpcSequenceTrack } from "../../render/render/anim/npc2.js";
import { actorPosition, npcMovementTrack, npcStandingTrack } from "../../scene_actor.js";
import { applyNpcFaceTile } from "../sync/NpcFaceTile.js";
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
    const exactUpdate = next.exactMove && next.exactMove !== previous?.exactMove;
    const tileUpdate = next.faceTile && next.faceTile !== previous?.faceTile;
    const movementTrack = previous?.spawn === next.spawn ? previous?.movementTrack : undefined;
    const path = applyPath(previous, next);
    const continuing = previous && path === previous.path;
    if (!continuing) previous = undefined;
    const actor = { ...previous, ...next, path, movementTrack, ends: previous?.ends ?? now };
    if (continuing && next.stepId !== previous.stepId) {
        actor.started = now;
        if (actor.sequenceTrack?.type.priority === 1) actor.sequenceTrack = undefined;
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
    if (exactUpdate) {
        applyNpcExactMove(actor, next.exactMove);
        // Another packet in this delivery may already have queued steps after the glide.
        if (next.stepId > next.exactMove.stepId) {
            applyPath({ ...actor, stepId: next.exactMove.stepId }, next);
        }
    }
    if (tileUpdate) applyNpcFaceTile(actor, next.faceTile);
    if (next.faceAngle && next.faceAngle !== previous?.faceAngle) {
        actor.targetRot = next.faceAngle.angle;
    }
    if (next.instantFaceAngle && next.instantFaceAngle !== previous?.instantFaceAngle) {
        actor.rotation = next.instantFaceAngle.angle;
    }
    actor.rotationCycle = previous?.rotationCycle ?? Math.floor(now / 20);
    actor.heading = -actor.targetRot * Math.PI / 1024;
    if (!actor.movementTrack) resolveNpcMovementSequence(actor);
    return actor;
}

function resolveNpcMovementSequence(actor) {
    const set = actor.movementSet;
    if (!set) return;
    const name = !actor.glide && actor.path.queue.length ? npcMovementTrack(actor, set) : npcStandingTrack(actor, set);
    const seqId = set.get(name) ?? -1;
    if (actor.movementTrack?.seqId !== seqId) {
        actor.movementTrack = { seqId, frameIndex: 0, animTick: 0, loopCount: 0 };
    }
    actor.movementTrack.type = actor.seqTypes.get(seqId);
    actor.movementName = name;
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
        if (actor.glide) {
            stepExactMove(actor, t);
            advanceSequence(actor, t);
            resolveNpcMovementSequence(actor);
            if (actor.movementTrack) stepNpcSequenceTrack(actor.movementTrack, false);
            continue;
        }
        stepNpcMovement(actor, time);
        advanceSequence(actor, t);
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
        resolveNpcMovementSequence(actor);
        if (actor.movementTrack) stepNpcSequenceTrack(actor.movementTrack, false);
        if (!actor.movementTrack?.type && !actor.sequenceTrack && !actor.path.queue.length && (actor.rotation === actor.targetRot || !actor.turnSpeed) &&
            actor.path.fromX === actor.path.x && actor.path.fromZ === actor.path.z &&
            time >= actor.ends && time >= (target?.ends ?? 0) && time >= (target?.forcedMove?.end ?? 0)) break;
    }
    actor.rotationCycle = cycle;
    actor.heading = -actor.targetRot * Math.PI / 1024;
}
