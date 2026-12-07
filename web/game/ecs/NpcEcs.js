import { stepNpcSequenceTrack } from "../../render/render/anim/npc2.js";
import { resolveNpcMovementSequenceIds } from "../../render/render/anim/npc.js";
import { stepNpcMovement } from "../movement/NpcMovementSync.js";
import { resolveNpcMovementSequence, updateNpcRotation } from "../movement/NpcClientTick.js";

export function npcActorId(slot, view = -1) {
    return view < 0 ? slot : (view + 1) * 65536 + slot;
}

export class NpcEcs {
    constructor() {
        this.actors = new Map();
        this.seqTypes = new Map();
        this.movementSets = new Map();
    }

    setMovementSet(type, sequences) {
        const set = new Map(Object.entries(sequences).filter(([, id]) => id >= 0));
        this.movementSets.set(type, set);
        for (const id of set.values()) {
            if (this.seqTypes.has(id)) continue;
            const definition = this.seqTypeLoader?.load(id);
            if (definition) this.seqTypes.set(id, definition);
        }
        return set;
    }

    removeForNpcInfo(frame, despawn) {
        for (const slot of frame.removals) despawn(slot);
    }

    updateClient(local, players, now) {
        for (const actor of this.actors.values()) {
            updateNpcClient(actor, local, players, this.actors, now);
        }
    }

    setTargetRot(id, angle) { this.actors.get(id).targetRot = angle & 2047; }
    setRotation(id, angle) { this.actors.get(id).rotation = angle & 2047; }
    setInteractionIndex(id, index) { this.actors.get(id).interactionIndex = index; }

    clearSeq(id) {
        const actor = this.actors.get(id);
        actor.sequenceStamp = actor.action.stamp;
        actor.sequenceTrack = undefined;
    }

    handleServerSequence(id, seqId, delay, cycle) {
        const actor = this.actors.get(id);
        actor.seqType = this.seqTypes.get(seqId) ?? this.seqTypeLoader?.load(seqId);
        applyServerSequence(actor, seqId, delay, cycle);
        actor.sequenceStamp = actor.action.stamp;
    }

    visibleNpcs(metadata, now) {
        const visible = [];
        for (const entry of metadata) {
            const id = npcActorId(entry.id, entry.worldViewId);
            const state = this.actors.get(id);
            if (!state || state.baseType !== entry.baseType) continue;
            const native = this.npcTypeLoader && resolveNpcMovementSequenceIds(this.npcTypeLoader, entry.type, entry.baseType);
            const assetType = native ? native.assetType : entry.assetType;
            const movementKey = String(assetType ?? entry.type);
            const movementSet = this.movementSets.get(movementKey) ??
                (native && this.setMovementSet(movementKey, native.sequences));
            const actor = { ...state, ...entry, id, interactionIndex: state.interactionIndex,
                worldViewId: state.worldViewId, assetType, footprintSize: entry.footprintSize,
                hasModel: entry.hasModel ?? this.hasNpcModel?.(entry.type), drawPriority: entry.drawPriority, action: state.action,
                turnSpeed: entry.turnSpeed ?? state.turnSpeed,
                movementSet,
                seqTypes: this.seqTypes };
            // A newly observed actor can already have an action from before its add.
            const track = actor.sequenceTrack;
            if (track && !track.type) {
                track.type = this.seqTypes.get(track.seqId) ?? this.seqTypeLoader?.load(track.seqId);
                if (track.type) {
                    for (let t = track.startCycle + 1; actor.sequenceTrack && t <= actor.rotationCycle; t++) {
                        advanceSequence(actor, t);
                    }
                }
            }
            if (entry.action && (!state.action || (state.action.stamp === entry.action.stamp &&
                actor.sequenceStamp !== entry.action.stamp))) {
                actor.action = { ...entry.action, receivedAt: now };
                actor.seqType = entry.action.seqId >= 0
                    ? this.seqTypes.get(entry.action.seqId) ?? this.seqTypeLoader?.load(entry.action.seqId) : undefined;
                const start = Math.floor(now / 20) - Math.floor(entry.action.age ?? 0);
                if (handleServerSequence(actor, start)) {
                    for (let t = start + 1; actor.sequenceTrack && t <= Math.floor(now / 20); t++) {
                        advanceSequence(actor, t);
                    }
                }
            }
            if (actor.action) {
                actor.action = { ...actor.action, age: (now - actor.action.receivedAt) / 20 + (actor.action.age ?? 0),
                    receivedAt: now };
            }
            if (!actor.movementTrack || movementSet !== state.movementSet) resolveNpcMovementSequence(actor);
            this.actors.set(id, actor);
            visible.push(actor);
        }
        return visible;
    }
}

// Accept the extended block after this packet's movement has entered the queue.
export function handleServerSequence(actor, startCycle) {
    const event = actor.action;
    if (!event || event.stamp === actor.sequenceStamp) return;
    if (event.seqId >= 0 && !actor.seqType) return;
    actor.sequenceStamp = event.stamp;
    if (event.seqId < 0) {
        actor.sequenceTrack = undefined;
        return;
    }
    return applyServerSequence(actor, event.seqId, event.delay, startCycle);
}

function applyServerSequence(actor, seqId, delay, startCycle) {
    const type = actor.seqType;
    const current = actor.sequenceTrack;
    if (current?.seqId === seqId) {
        const mode = type?.replyMode ?? 2;
        if (mode === 2) current.loopCount = 0;
        if (mode !== 1) return;
    } else if (current && (type?.forcedPriority ?? 5) < (current.type?.forcedPriority ?? 5)) {
        return;
    }
    actor.sequenceTrack = { seqId, type, startCycle, delay,
        pathLength: current?.seqId === seqId ? current.pathLength : actor.path.queue.length,
        frameIndex: 0, animTick: 0, loopCount: 0 };
    return true;
}

export function advanceSequence(actor, cycle) {
    const track = actor.sequenceTrack;
    if (!track?.type || cycle <= track.startCycle) return;
    if (track.delay === 1 && track.type.precedenceAnimating === 1 && track.pathLength > 0) return;
    if (track.delay > 0) track.delay--;
    if (!track.delay && stepNpcSequenceTrack(track, true)) actor.sequenceTrack = undefined;
}

export function startExactMove(actor, glide) {
    actor.glide = glide;
    actor.path.queue.length = 0;
    actor.path.x = actor.path.fromX = glide.fromX;
    actor.path.z = actor.path.fromZ = glide.fromZ;
    actor.targetRot = glide.rotation;
}

export function stepExactMove(actor, cycle) {
    const { path, glide } = actor;
    path.fromX = path.x;
    path.fromZ = path.z;
    actor.targetRot = glide.rotation;
    if (cycle >= glide.end) {
        path.x = glide.toX;
        path.z = glide.toZ;
        actor.glide = undefined;
    } else {
        if (cycle <= glide.start) return;
        const elapsed = cycle - glide.start, remaining = glide.end - cycle;
        const duration = glide.end - glide.start;
        path.x = Math.trunc((elapsed * glide.toX + remaining * glide.fromX) / duration);
        path.z = Math.trunc((elapsed * glide.toZ + remaining * glide.fromZ) / duration);
    }
    actor.rotation = glide.rotation;
}

export function updateNpcClient(actor, local, players, npcs, now) {
    const index = actor.interactionIndex;
    const playerId = index - 0x10000;
    const target = index >= 0x10000
        ? (local?.serverId === playerId ? local : players.get(playerId))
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
        updateNpcRotation(actor, target, time);
        resolveNpcMovementSequence(actor);
        if (actor.movementTrack) stepNpcSequenceTrack(actor.movementTrack, false);
        if (!actor.movementTrack?.type && !actor.sequenceTrack && !actor.path.queue.length && (actor.rotation === actor.targetRot || !actor.turnSpeed) &&
            actor.path.fromX === actor.path.x && actor.path.fromZ === actor.path.z &&
            time >= actor.ends && time >= (target?.ends ?? 0) && time >= (target?.forcedMove?.end ?? 0)) break;
    }
    actor.rotationCycle = cycle;
    actor.heading = -actor.targetRot * Math.PI / 1024;
}
