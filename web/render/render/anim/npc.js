import { sampleNpcAction, sampleNpcMovement } from "./npc2.js";

export function shouldLayerNpcMovementSequence(action, movementSeqId, idleSeqId) {
    if (action.seqId < 0 || !(movementSeqId >= 0) || movementSeqId === idleSeqId) return false;
    return action.skeletalId !== undefined
        ? Array.isArray(action.skeletalMasks)
        : Array.isArray(action.masks) && action.masks.length > 0;
}

// Ordinary NPCs have their own sequence state. Frame assets and mesh preparation
// are shared with the other actor renderer.
export function createNpcActionRenderer(ensureBaseForAppearance, drawGroup, dynamicUpdateBuffersFor) {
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
        getFrameGeometry(npc) {
            const action = sampleNpcAction(npc);
            if (!action) return;
            const base = ensureBaseForAppearance("action-" + npc.modelType);
            if (!base) return;
            const movement = npc.movementTrack;
            const seqId = movement?.seqId;
            if (movement?.type && shouldLayerNpcMovementSequence(action, seqId, npc.movementSet?.get("idle"))) {
                const sequence = movement.type;
                const { index, next, blend } = sampleNpcMovement(movement);
                if (sequence.skeletalDuration) {
                    action.overlay = { seqId, skeletalId: sequence.skeletalId, frame: index };
                } else {
                    action.overlay = { seqId, frame: index, frameId: sequence.frameIds[index],
                        nextId: sequence.frameIds[next], alpha: blend };
                }
            }
            const group = drawGroup(base, action);
            return group ? dynamicUpdateBuffersFor(group) : base;
        },
    };
}
