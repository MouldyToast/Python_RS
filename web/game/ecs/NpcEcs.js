import { applyNpcBlocksBinary, npcActorId } from "../OsrsClient.js";

// Server tile and sequence state for ordinary NPCs in the observer's root world.
import { stepNpcSequenceTrack } from "../../render/render/anim/npc2.js";
import { applyNpcReadd, applyNpcUpdate } from "../movement/NpcMovementSync.js";
const spawnDirection = [6, 5, 3, 0, 1, 2, 4, 7];

export class NpcEcs {
    constructor() {
        this.actors = new Map();
        this.seqTypes = new Map();
        this.movementSets = new Map();
    }

    applyNpcInfoFrame(frame, receivedAt, tick, view = -1) {
        for (const id of frame.removals) this.actors.delete(npcActorId(id, view));
        for (const n of frame.spawns) {
            const id = npcActorId(n.npcId, view);
            const existing = this.actors.get(id);
            if (existing) {
                existing.worldViewId = n.worldViewId ?? -1;
                applyNpcReadd(existing, n);
                existing.exactMove = undefined;
                continue;
            }
            const actor = { interactionIndex: -1 };
            Object.assign(actor, { worldViewId: n.worldViewId ?? -1, baseType: n.typeId, x: n.tileX, z: n.tileY,
                exactMove: undefined, faceTile: undefined, faceAngle: undefined, instantFaceAngle: undefined,
                spawn: {},
                steps: [], stepId: 0, level: n.level, rotation: n.rot, direction: spawnDirection[n.rot >> 8] });
            this.actors.set(id, actor);
        }
        for (const { npcId, directions, traversals } of frame.movements) {
            const actor = this.actors.get(npcActorId(npcId, view));
            applyNpcUpdate(actor, directions, traversals);
            actor.direction = spawnDirection[actor.rotation >> 8];
        }
        for (const [id, block] of frame.updateBlocks) {
            applyNpcBlocksBinary(this.actors.get(npcActorId(id, view)), block, receivedAt, tick);
        }
    }

    visibleNpcs(metadata, now) {
        const visible = [];
        for (const entry of metadata) {
            const id = npcActorId(entry.id, entry.worldViewId);
            const actor = this.actors.get(id);
            if (!actor || actor.baseType !== entry.baseType) continue;
            const action = actor.action;
            visible.push({ ...entry, ...actor, id, seqTypes: this.seqTypes,
                movementSet: this.movementSets.get(String(entry.assetType ?? entry.type)), seqType: this.seqTypes.get((action ?? entry.action)?.seqId), action: action
                ? { ...action, age: (now - action.receivedAt) / 20, receivedAt: now }
                : entry.action && { ...entry.action, receivedAt: now } });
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
    const type = actor.seqType;
    const current = actor.sequenceTrack;
    if (current?.seqId === event.seqId) {
        const mode = type.replyMode ?? 2;
        if (mode === 2) current.loopCount = 0;
        if (mode !== 1) return;
    } else if (current && (type.forcedPriority ?? 5) < (current.type.forcedPriority ?? 5)) {
        return;
    }
    actor.sequenceTrack = { seqId: event.seqId, type, startCycle, delay: event.delay,
        pathLength: current?.seqId === event.seqId ? current.pathLength : actor.path.queue.length,
        frameIndex: 0, animTick: 0, loopCount: 0 };
    return true;
}

export function advanceSequence(actor, cycle) {
    const track = actor.sequenceTrack;
    if (!track || cycle <= track.startCycle) return;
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
