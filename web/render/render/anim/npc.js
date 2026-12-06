import { sampleNpcAction } from "./npc2.js";

// Ordinary NPCs have their own sequence state. Frame assets and mesh preparation
// are shared with the other actor renderer.
export function createNpcActionRenderer(seqTypeLoader, ensureBaseForAppearance, drawGroup, dynamicUpdateBuffersFor) {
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
        getFrameGeometry(npc, now, movement, movementTime, idleId) {
            const action = sampleNpcAction(npc);
            if (!action) return;
            const base = ensureBaseForAppearance("action-" + npc.modelType);
            if (!base) return;
            const seqId = movement?.sequenceId;
            const masked = action.skeletalId === undefined ? action.masks?.length : action.skeletalMasks;
            if (masked && seqId >= 0 && seqId !== idleId && movementTime) {
                const sequence = seqTypeLoader.load(seqId);
                const { index, next, blend } = movementTime;
                if (sequence?.skeletalDuration > index) {
                    action.overlay = { seqId, skeletalId: sequence.skeletalId, frame: index };
                } else if (sequence?.frameIds?.[index] !== undefined) {
                    action.overlay = { seqId, frame: index, frameId: sequence.frameIds[index],
                        nextId: sequence.frameIds[next], alpha: blend };
                }
            }
            const group = drawGroup(base, action);
            return group ? dynamicUpdateBuffersFor(group) : base;
        },
    };
}
