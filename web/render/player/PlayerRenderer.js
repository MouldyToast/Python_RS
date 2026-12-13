import {isForcedMovementActive, isPlayerMoving} from "../../game/ecs/PlayerEcs.js";
import { getPerformancePolicy } from "../../game/performance/PerformancePolicy.js";
import { actorPosition } from "../../scene_actor.js";
import { createNpcActionRenderer } from "../render/anim/npc.js";
import { getCacheKey } from "../../rs/config/player/PlayerAppearance.js";
import { withActionSeqHandItems } from "../../rs/config/player/Equipment.js";
import { createPlayerAnimController } from "../../game/PlayerAnimController.js";
import { animationModel, copyAnimated } from "../../rs/model/ModelAnimation.js";
import { animateFrame, animateInterleavedFrames } from "../../rs/model/seq/FrameInterpolation.js";
import { createPlayerSequenceLoaders } from "../../rs/model/seq/SeqFrameLoader.js";
import { buildNpcGeometry } from "../buffer/SceneBuffer.js";
import { actorGeometry } from "../../scene_geometry.js";
import { LabelPose, LabelRig, restMeshLabels } from "./LabelPose.js";

const DEFAULT_APPEARANCE = "default";
const BASE_CACHE_SIZE = 24;
const MATRIX_CACHE_SIZE = 512;
const POSE_CACHE_BYTES = 16 * 1024 * 1024;

// Revision 243 player grip, hold and trim sequences for the raft, skiff and sloop.
const HELM_ACTION_SEQUENCES = new Set([
    13340, 13341, 13342, 13343, 13344,
    13351, 13352, 13353, 13354, 13355,
    13362, 13363, 13364, 13365, 13366,
]);

// Raft helm actions share the native integer player pose with the
// corresponding helm keyframes. GPU labels use fractional pivots and rotations.
function isRaftHelmAction(seqId) {
    return seqId >= 13340 && seqId <= 13344;
}

export function playerRaftHelmLift(player, worldViewId, defaultLift) {
    const action = player.path?.actionPose;
    return (worldViewId ?? -1) >= 0 && isRaftHelmAction(action?.seqId)
        ? action.sequence?.verticalOffset ?? defaultLift : defaultLift;
}

export function playerHelmDepthMask(player, worldViewId) {
    const sequence = player.path?.actionPose?.seqId;
    if ((worldViewId ?? -1) < 0 || !HELM_ACTION_SEQUENCES.has(sequence)) return 0;
    return sequence <= 13344 ? 3 : 1; // Left hand and sleeve, plus the right foot on the raft.
}

export function shouldUseUnanimatedIdlePlayer(activePlayerCount, lowPriority, moving, actionActive, movementSeqId, idleSeqId) {
    return activePlayerCount > getPerformancePolicy().unanimatedPlayerCount &&
        lowPriority && !moving && !actionActive && movementSeqId === idleSeqId;
}

export function getRenderPlayersForMap(players, controlledPlayer, playerPosition, positions, maxPlayers) {
    if (players.length <= maxPlayers) return players;
    const target = controlledPlayer.combatTargetPlayerIndex;
    const distance = player => {
        if (player === controlledPlayer || player.id === target) return -1;
        const {x, z} = positions.get(player);
        return (x - playerPosition.x) ** 2 + (z - playerPosition.z) ** 2;
    };
    return players.sort((a, b) => distance(a) - distance(b)).slice(0, maxPlayers);
}

export function createPlayerRenderer({
    worker, signal, seqTypeLoader: archiveSeqTypeLoader, cacheAnimationLoaders, textureSize, defaultPlayer, createBuffer, uploadActor, releaseBuffer,
    assignMaterial, uploadMaterials, poseTexture, scheduleDraw, getResidentNpcMovement, transparentTextures,
}) {
    const appearanceBaseCache = new Map();
    const sampledAppearance = new Map();
    const lastRenderableAppearance = new Map();
    const geometryCache = new Map();
    const poseCache = new Map();
    let geometryBytes = 0;
    const lifetime = new AbortController();
    const animationSignal = AbortSignal.any([signal, lifetime.signal]);
    const { seqTypeLoader, seqFrameLoader, skeletalSeqLoader } = createPlayerSequenceLoaders(animationSignal, scheduleDraw, archiveSeqTypeLoader, cacheAnimationLoaders);
    const npcActions = createNpcActionRenderer(ensureBaseForAppearance, drawGroup, dynamicUpdateBuffersFor, key => geometryCache.get(key) ?? getResidentNpcMovement?.(key));
    const animationController = createPlayerAnimController(seqTypeLoader);

    function uploadGeometry(geometry, labels, opaqueEnd, npcType) {
        const buffer = createBuffer();
        try {
            uploadActor(buffer, geometry, labels, opaqueEnd, npcType);
        } catch (error) {
            releaseBuffer(buffer);
            throw error;
        }
        return { buffer, count: geometry.length };
    }

    function releasePose(key, pose) {
        releaseBuffer(pose.buffer);
        geometryBytes -= pose.bytes;
        geometryCache.delete(key);
    }

    function releaseBase(key, entry) {
        appearanceBaseCache.delete(key);
        entry.controller.abort();
        if (!entry.base) return;
        releaseBuffer(entry.base.buffer);
        for (const [poseKey, pose] of geometryCache) {
            if (pose.appearance === key) releasePose(poseKey, pose);
        }
    }

    async function loadBaseForAppearance(key, entry) {
        const current = () => !animationSignal.aborted && appearanceBaseCache.get(key) === entry;
        try {
            const npcAction = key.startsWith("action-");
            const model = npcAction
                ? await worker.queueLoad("npc-model", { type: key.slice(7), textureSize }, entry.controller.signal)
                : await worker.queueLoad("worn-player", { equipment: key, textureSize }, entry.controller.signal);
            if (!model || !current()) return;
            const { meshes, textures, textureScrolls } = model;
            const layers = new Map();
            for (const [id] of textures) {
                const layer = assignMaterial(id);
                if (layer !== undefined) layers.set(id, layer);
            }
            await uploadMaterials(textures, textureScrolls, current);
            if (!current()) return;
            // NpcModelLoader builds the lit, scaled rest model before the player applies its action.
            if (!npcAction && model.scale && model.scale.some(value => value !== 128)) {
                for (const mesh of meshes) {
                    mesh.lightingVertices = mesh.vertices;
                    mesh.vertices = mesh.vertices.map((v, i) => Math.trunc(v * model.scale[i % 3 === 1 ? 1 : 0] / 128));
                }
            }
            const lighting = { ambient: model.ambient, contrast: model.contrast };
            const models = meshes.map(animationModel);
            // At the pinned TSPS revision Model.calculateBounds() leaves xMid/zMid
            // unset, so both centre offsets used by PlayerRenderer are zero.
            const rig = !npcAction && models.length === 1 ? LabelRig.of(models[0]) : undefined;
            const labels = !npcAction && restMeshLabels(meshes);
            const scale = npcAction ? model.scale : undefined;
            const options = {layers, ...lighting};
            const frame = npcAction ? buildNpcGeometry(meshes, scale, options, transparentTextures)
                : {geometry: actorGeometry(meshes, scale, undefined, options)};
            const npcType = npcAction ? Number(key.slice(7)) : undefined;
            entry.base = { ...uploadGeometry(frame.geometry, labels, frame.opaqueEnd, npcType),
                scale, npcType,
                appearance: key, models, layers, rig, lighting };
            scheduleDraw();
        } catch (error) {
            if (!current()) return;
            entry.retryAt = performance.now() + 3000;
            console.warn("Could not prepare player appearance", error);
        }
    }

    function ensureBaseForAppearance(key) {
        if (key === null) return;
        const entry = appearanceBaseCache.get(key);
        if (entry && !(entry.retryAt <= performance.now())) {
            appearanceBaseCache.delete(key);
            appearanceBaseCache.set(key, entry);
            return entry.base;
        }
        if (animationSignal.aborted) return;
        const pending = { controller: new AbortController() };
        appearanceBaseCache.set(key, pending);
        void loadBaseForAppearance(key, pending);
    }

    function resolveRenderableAppearance(player, key = getCacheKey(player)) {
        if (key === null) return;
        const previous = lastRenderableAppearance.get(player.id);
        const last = previous?.name === player.name ? previous?.base : undefined;
        const base = ensureBaseForAppearance(key) ??
            (key === DEFAULT_APPEARANCE && !last ? defaultPlayer : undefined);
        if (base) {
            lastRenderableAppearance.set(player.id, { name: player.name, appearance: key, base });
            return base;
        }
        return last;
    }

    function update(local, players) {
        const active = new Map([[local.id, local], ...players]);
        animationController.retain(active);
        const visible = new Set([DEFAULT_APPEARANCE]);
        ensureBaseForAppearance(DEFAULT_APPEARANCE);
        const retained = new Set();
        for (const [id, previous] of lastRenderableAppearance) {
            const player = active.get(id);
            if (!player || player.name !== previous.name) lastRenderableAppearance.delete(id);
            else retained.add(previous.appearance);
        }
        for (const [id, sampled] of sampledAppearance) {
            const player = active.get(id);
            if (player && player.name === sampled.name && getCacheKey(player) === sampled.wornKey) visible.add(sampled.key);
            else sampledAppearance.delete(id);
        }
        for (const player of active.values()) {
            const key = getCacheKey(player);
            visible.add(key);
            ensureBaseForAppearance(key);
        }
        for (const [key, entry] of appearanceBaseCache) {
            if (visible.has(key) || retained.has(key) || npcActions.activeBases.has(key)) continue;
            if (!entry.base || appearanceBaseCache.size > BASE_CACHE_SIZE) releaseBase(key, entry);
        }
    }

    function drawGroup(base, sample, integerPose = false) {
        if (!sample || !base?.models) return;
        const primary = loadSample(sample);
        if (!primary) return;
        let overlay = sample.overlay && loadSample(sample.overlay);
        if (base.appearance.startsWith("action-") && sample.overlay && !overlay) return;
        if (primary.sequence && overlay?.sequence &&
            primary.sequence.baseId !== overlay.sequence.baseId) overlay = undefined;
        if (primary.sequence && !overlay && !base.models.some(model => model.hasBoneWeights ||
            primary.sequence.alphaCurves.some(([labels]) => labels.some(label => model.faceLabels[label]?.length)))) return;
        const key = [base.appearance, primary.key, overlay?.key].join("|") + (integerPose ? "|integer" : "");
        return { ...primary, key, base, overlay, integerPose, masks: sample.masks, skeletalMasks: sample.skeletalMasks };
    }

    function loadSample(sample) {
        if (sample.skeletalId === undefined) return loadFrameSample(sample);
        const sequence = skeletalSeqLoader.load(sample.skeletalId);
        if (!sequence) return;
        return { sequence, tick: sample.frame, key: `skeletal|${sample.seqId}|${sample.frame}` };
    }

    function loadFrameSample(sample) {
        const frame = seqFrameLoader.load(sample.frameId);
        if (!frame) return;
        return { key: `${sample.seqId}|${sample.frame}`, frame };
    }

    function poseFor(group) {
        const { key, base, frame } = group;
        if (group.integerPose || !base.rig || !frame || group.overlay?.sequence) return;
        if (poseCache.has(key)) {
            const cached = poseCache.get(key);
            poseCache.delete(key);
            poseCache.set(key, cached);
            return cached;
        }
        const pose = new LabelPose(base.rig);
        animateInterleavedFrames(pose, group);
        const matrices = pose.needsCpu ? undefined : pose.finish();
        poseCache.set(key, matrices);
        if (poseCache.size > MATRIX_CACHE_SIZE) poseCache.delete(poseCache.keys().next().value);
        return matrices;
    }

    // TSPS dynamicUpdateBuffersFor: upload and cache only the requested CPU pose.
    function dynamicUpdateBuffersFor(group) {
        const { key, base, sequence, tick, overlay, skeletalMasks } = group;
        const cached = geometryCache.get(key);
        if (cached) {
            geometryCache.delete(key);
            geometryCache.set(key, cached);
            return cached;
        }
        const mask = skeletalMasks && new Set(skeletalMasks);
        let skeletal;
        if (sequence) {
            skeletal = overlay && mask
                ? sequence.poseAt(tick, mask, false, overlay.sequence, overlay.tick)
                : sequence.frameAt(tick);
        } else if (overlay?.sequence) {
            const pose = mask ? overlay.sequence.poseAt(overlay.tick, mask, true)
                : overlay.sequence.frameAt(overlay.tick);
            skeletal = { matrices: pose.matrices, alphas: [] };
        }
        const meshes = base.models.map(model => {
            const animated = copyAnimated(model, !group.integerPose && !base.appearance.startsWith("action-"));
            if (skeletal) animated.animateSkeletal(skeletal);
            if (sequence && overlay?.frame) {
                const selected = group.masks?.length ? new Set(group.masks) : undefined;
                animateFrame(animated, overlay.frame, overlay.next, overlay.blend, selected, true);
            } else if (overlay?.sequence && !sequence) {
                animateFrame(animated, group.frame, group.next, group.blend, new Set(group.masks), false);
            } else if (!sequence) {
                animateInterleavedFrames(animated, group);
            }
            return animated.finish();
        });
        const options = { ...base.lighting, layers: base.layers, restMeshes: base.models.map(model => model.mesh) };
        const {geometry, opaqueEnd} = base.npcType !== undefined
            ? buildNpcGeometry(meshes, base.scale, options, transparentTextures)
            : {geometry: actorGeometry(meshes, base.scale, undefined, options)};
        const labels = base.npcType === undefined ? restMeshLabels(meshes) : undefined;
        const pose = { ...uploadGeometry(geometry, labels, opaqueEnd, base.npcType),
            appearance: base.appearance, bytes: geometry.byteLength + (labels?.byteLength ?? 0) };
        geometryCache.set(key, pose);
        geometryBytes += pose.bytes;
        return pose;
    }

    return {
        update,
        resolveRenderableAppearance,
        animationController,
        npcActions,
        seqTypeLoader,
        selectRenderPlayers(players, controlledPlayer, now) {
            const maxPlayers = getPerformancePolicy().maxPlayersPerMap;
            if (!Number.isFinite(maxPlayers)) return players;
            const positions = new Map();
            const byMap = new Map();
            for (const player of [controlledPlayer, ...players]) {
                const position = actorPosition(player, now);
                positions.set(player, position);
                const key = `${player.worldViewId ?? -1}:${(position.x + 0.5) >> 6},${(position.z + 0.5) >> 6}`;
                const group = byMap.get(key);
                if (group) group.push(player);
                else byMap.set(key, [player]);
            }
            const selected = new Set();
            for (const group of byMap.values()) {
                for (const player of getRenderPlayersForMap(group, controlledPlayer, positions.get(controlledPlayer), positions, maxPlayers)) {
                    selected.add(player);
                }
            }
            return players.filter(player => selected.has(player));
        },
        preparePoses(players, now, activePlayerCount = players.length, controlledPlayer) {
            const result = new Map();
            const groups = new Map();
            for (const player of players) {
                const action = (player.path ? player.path.actionPose : animationController.sampleAction(player, now)) ?? null;
                const key = player.npcTransformationId === undefined
                    ? getCacheKey(player, withActionSeqHandItems(player.equipment ?? DEFAULT_APPEARANCE, action))
                    : getCacheKey(player);
                sampledAppearance.set(player.id, { name: player.name, wornKey: getCacheKey(player), key });
                const base = resolveRenderableAppearance(player, key);
                const sample = animationController.sample(player, now, action);
                const lowPriority = controlledPlayer !== undefined && player !== controlledPlayer &&
                    player.id !== controlledPlayer.combatTargetPlayerIndex && (player.worldViewId ?? -1) < 0;
                const moving = player.path ? isPlayerMoving(player) || isForcedMovementActive(player, now) ||
                    player.path.rotation !== player.path.targetRot : now < player.ends || now < player.turnEnds;
                const unanimated = shouldUseUnanimatedIdlePlayer(activePlayerCount, lowPriority, moving, !!action,
                    sample?.seqId, player.anim?.[0] ?? 808);
                const integerPose = (player.onWorldEntity || (player.worldViewId ?? -1) >= 0) && isRaftHelmAction(action?.seqId);
                const group = drawGroup(base, unanimated ? undefined : sample, integerPose);
                if (!group) {
                    if (base) result.set(player, base);
                    continue;
                }
                const existing = groups.get(group.key);
                if (existing) existing.players.push(player);
                else groups.set(group.key, { ...group, players: [player] });
            }
            const matrices = new Map();
            if (poseTexture) {
                for (const group of groups.values()) {
                    const pose = poseFor(group);
                    if (pose) matrices.set(group.key, pose);
                }
            }
            const rows = poseTexture?.preparePoses(matrices);
            for (const group of groups.values()) {
                const poseRow = rows?.get(group.key);
                const model = poseRow === undefined ? dynamicUpdateBuffersFor(group) : { ...group.base, poseRow };
                for (const player of group.players) result.set(player, model);
            }
            return result;
        },
        endFrame() {
            for (const [key, pose] of geometryCache) {
                if (geometryBytes <= POSE_CACHE_BYTES) break;
                releasePose(key, pose);
            }
        },
        dispose() {
            lifetime.abort();
            for (const [key, entry] of appearanceBaseCache) releaseBase(key, entry);
            sampledAppearance.clear();
            lastRenderableAppearance.clear();
            poseCache.clear();
        },
    };
}
