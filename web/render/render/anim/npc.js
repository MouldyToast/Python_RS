import { createPlayerAnimController } from "../../../game/PlayerAnimController.js";

// Ordinary NPCs have their own sequence state. Frame assets and mesh preparation
// are shared with the other actor renderer.
export function createNpcActionRenderer(seqTypeLoader, ensureBaseForAppearance, drawGroup, dynamicUpdateBuffersFor) {
    const npcActions = createPlayerAnimController(seqTypeLoader);
    const activeBases = new Set();
    const seen = new Map();
    return {
        activeBases,
        update(npcs, now) {
            npcActions.retain(npcs);
            for (const id of seen.keys()) if (!npcs.has(id)) seen.delete(id);
            activeBases.clear();
            for (const npc of npcs.values()) {
                if (!npc.action) continue;
                const action = npcActions.sampleAction(npc, now, npc.type);
                if (!action && (npc.action.seqId < 0 || npc.action.stamp === seen.get(npc.id))) continue;
                seen.set(npc.id, npc.action.stamp);
                const key = "action-" + npc.modelType;
                activeBases.add(key);
                ensureBaseForAppearance(key);
            }
        },
        getFrameGeometry(npc, now, movement, movementTime, idleId) {
            if (!npc.action) return;
            const action = npcActions.sampleAction(npc, now, npc.type);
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
