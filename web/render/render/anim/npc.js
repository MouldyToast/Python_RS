import { NpcPoseHistory } from "../../npc/AsyncNpcPoseCache.js";
import { sampleNpcAction } from "./npc2.js";
import { getNpcMovementSeqSet } from "../../../rs/config/npctype/NpcType.js";

export function resolveNpcMovementSequenceIds(npcTypeLoader, typeId, baseTypeId) {
    const visible = npcTypeLoader.load(typeId);
    if (!visible) return;
    const parent = typeId !== baseTypeId ? npcTypeLoader.load(baseTypeId) : undefined;
    const sequences = getNpcMovementSeqSet(visible, parent);
    const assetType = sequences === parent?.sequences ? `${typeId}-${baseTypeId}` : undefined;
    return {assetType, sequences};
}

export function shouldLayerNpcMovementSequence(action, movementSeqId, idleSeqId) {
    if (action.seqId < 0 || !(movementSeqId >= 0) || movementSeqId === idleSeqId) return false;
    return action.skeletalId !== undefined
        ? Array.isArray(action.skeletalMasks)
        : Array.isArray(action.masks) && action.masks.length > 0;
}

// Ordinary NPCs have their own sequence state. Frame assets and mesh preparation
// are shared with the other actor renderer.
export function createNpcActionRenderer(ensureBaseForAppearance, drawGroup, dynamicUpdateBuffersFor, getResident) {
    const history = new NpcPoseHistory();
    const exact = new WeakMap();
    function remember(npc, family, key, now) {
        history.rememberShown(npc.spawn ?? npc, npc.type ?? npc.modelType, family, key, now);
    }
    function fallback(npc, family, now) {
        return history.getFallback(npc.spawn ?? npc, npc.type ?? npc.modelType, family, now, getResident);
    }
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
        release(npc) {
            history.release(npc.spawn ?? npc);
            exact.delete(npc);
        },
        rememberMovementShown(npc, track, buffer, now) {
            remember(npc, `${track.sequenceId}:-1`, buffer, now);
        },
        getMovementFallback(npc, track, now) {
            return fallback(npc, `${track?.sequenceId ?? track?.seqId ?? -1}:-1`, now);
        },
        rememberActionShown(npc, pose, now) {
            const match = exact.get(npc);
            if (match && match.pose === pose) remember(npc, match.family, match.key, now);
        },
        getFrameGeometry(npc, now = performance.now()) {
            exact.delete(npc);
            const action = sampleNpcAction(npc);
            if (!action) return;
            const base = ensureBaseForAppearance("action-" + npc.modelType);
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
            const group = base && drawGroup(base, action);
            const family = `${action.seqId}:${action.overlay?.seqId ?? -1}`;
            if (group) {
                const pose = dynamicUpdateBuffersFor(group);
                if (pose?.count > 0) {
                    exact.set(npc, { pose, family, key: group.key });
                    return pose;
                }
            }
            return fallback(npc, family, now) ?? base;
        },
    };
}
