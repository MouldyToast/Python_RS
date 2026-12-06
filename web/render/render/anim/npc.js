import { NpcActionPoseHistory } from "../../npc/AsyncNpcPoseCache.js";
import { sampleNpcAction } from "./npc2.js";

export function shouldLayerNpcMovementSequence(action, movementSeqId, idleSeqId) {
    if (action.seqId < 0 || !(movementSeqId >= 0) || movementSeqId === idleSeqId) return false;
    return action.skeletalId !== undefined
        ? Array.isArray(action.skeletalMasks)
        : Array.isArray(action.masks) && action.masks.length > 0;
}

// Ordinary NPCs have their own sequence state. Frame assets and mesh preparation
// are shared with the other actor renderer.
export function createNpcActionRenderer(ensureBaseForAppearance, drawGroup, dynamicUpdateBuffersFor, getResident) {
    const history = new NpcActionPoseHistory();
    const activeBases = new Set();
    return {
        activeBases,
        update(npcs) {
            activeBases.clear();
            for (const npc of npcs.values()) {
                if (!npc.sequenceTrack) continue;
                const key = "action-" + npc.modelType;
                activeBases.add(key);
                ensureBaseForAppearance(key);
            }
        },
        getFrameGeometry(npc, now = performance.now()) {
            const action = sampleNpcAction(npc);
            if (!action) return;
            const base = ensureBaseForAppearance("action-" + npc.modelType);
            if (!base) return;
            const movement = npc.movementTrack;
            const seqId = movement?.seqId;
            if (movement?.type && shouldLayerNpcMovementSequence(action, seqId, npc.movementSet?.get("idle"))) {
                const sequence = movement.type;
                const index = movement.frameIndex;
                if (sequence.skeletalDuration) {
                    action.overlay = { seqId, skeletalId: sequence.skeletalId, frame: index };
                } else {
                    action.overlay = { seqId, frame: index, frameId: sequence.frameIds[index] };
                }
            }
            const group = drawGroup(base, action);
            const owner = npc.spawn ?? npc;
            const family = `${action.seqId}:${action.overlay?.seqId ?? -1}`;
            if (group) {
                const pose = dynamicUpdateBuffersFor(group);
                if (pose) {
                    history.rememberShown(owner, npc.modelType, family, group.key, now);
                    return pose;
                }
            }
            return history.getFallback(owner, npc.modelType, family, now, getResident) ?? base;
        },
    };
}
