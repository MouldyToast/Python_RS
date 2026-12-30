import { getPaletteBrightness, setPaletteBrightness } from "../../rs/util/ColorUtil.js";
import { getMapSquareId } from "../../rs/map/MapFileIndex.js";
import { ArchiveMapElementTypeLoader } from "../../rs/config/meltype/MapElementTypeLoader.js";
import {MinimapImageRenderer} from "../../rs/map/MinimapImageRenderer.js";
import { ObjModelLoader } from "../../rs/config/objtype/ObjModelLoader.js";
import { buildGroundItemGeometry } from "../../render/ground/GroundItemMeshBuilder.js";
import { BuildSteps } from "../../common/utils/BuildSteps.js";
import { Dat2CacheLoaderFactory } from "../../rs/cache/loader/Dat2CacheLoaderFactory.js";
import { CacheSystem } from "../../rs/cache/CacheSystem.js";
import { CacheIndex, GroupCache } from "../../rs/cache/CacheIndex.js";
import { Js5RangeClient } from "../../rs/cache/js5/Js5RangeClient.js";
import { Js5Persistence } from "../../rs/cache/js5/Js5Persistence.js";
import { WorkerJs5Coordinator } from "../../rs/cache/js5/Js5Coordinator.js";
import { PresenceBitset } from "../../rs/cache/js5/PresenceBitset.js";
import { SparseDat2 } from "../../rs/cache/store/SparseDat2.js";
import { LocModelLoader } from "../../rs/config/loctype/LocModelLoader.js";
import { loadFloorMaterials } from "../../rs/config/floortype/FloorTypeLoader.js";
import { scenerySharesNormals } from "../../rs/scene/SceneNormals.js";
import { SceneBuilder } from "../../rs/scene/SceneBuilder.js";
import { runWithSparseRetry } from "./SparseRetry.js";
import { WorldMapTileJob } from "./WorldMapTileJob.js";
import { NpcPoseJob } from "./NpcPoseJob.js";
import { renderMesh } from "../../rs/model/ModelData.js";
import { PlayerModelLoader } from "../../rs/config/player/PlayerModelLoader.js";
import { NpcModelLoader } from "../../rs/config/npctype/NpcModelLoader.js";
import { DynamicNpcAnimLoader } from "../../render/npc/DynamicNpcAnimLoader.js";
import { GfxCache } from "../../render/gfx/GfxCache.js";
import { buildNpcGeometry } from "../../render/buffer/SceneBuffer.js";
import { loadInstanceMinimapData, loadMinimap, loadMinimapData, SdMapDataLoader, getSceneChunkCache, usesSceneChunks, applySquareLocs, projectInstance, squareNpcInstances } from "../../render/loader/SdMapDataLoader.js";
import { createTerrainInput, mapNeighbors } from "../../render/loader/SdMapLoaderInput.js";
import { resolveScenery } from "../../scene_geometry.js";
import { setSceneChunkCacheLimits } from "../../render/loader/SceneChunkCache.js";
import { VarManager } from "../../rs/config/vartype/VarManager.js";
import { completedCacheKey, completedExclusion, fragmentCacheKey, completedRecord, validCompleted, residentSquare, recordVarReads,
    isCacheable, shouldStore, dropLoadedTextures, varReadsMatch, cacheKey, createMapSquareCache,
    setMapSquareCacheLimit, terrainCacheKey } from "./MapSquareCache.js";

function textureLevels(data, size) {
    // Mip preparation mutates and transfers its input. Keep the cached layer reusable.
    const rgba = data instanceof Uint8Array ? data.slice() : Uint8Array.from(atob(data), value => value.charCodeAt(0));
    // Mipmaps blend transparent texels, so upload premultiplied colours.
    for (let i = 0; i < rgba.length; i += 4) {
        const alpha = rgba[i + 3] / 255;
        if (alpha === 1) continue;
        rgba[i] *= alpha;
        rgba[i + 1] *= alpha;
        rgba[i + 2] *= alpha;
    }
    if (!Number.isInteger(size) || size < 1 || (size & (size - 1)) || rgba.length !== size * size * 4) {
        throw new Error("Invalid scene texture dimensions.");
    }
    const levels = [rgba];
    let previous = rgba;
    for (let width = size; width > 1; width >>= 1) {
        const nextWidth = width >> 1;
        const next = new Uint8Array(nextWidth * nextWidth * 4);
        const stride = width * 4;
        for (let y = 0; y < nextWidth; y++) {
            for (let x = 0; x < nextWidth; x++) {
                const source = y * 2 * stride + x * 8;
                const target = (y * nextWidth + x) * 4;
                for (let channel = 0; channel < 4; channel++) {
                    const offset = source + channel;
                    next[target + channel] = (previous[offset] + previous[offset + 4] +
                        previous[offset + stride] + previous[offset + stride + 4] + 2) >> 2;
                }
            }
        }
        levels.push(next);
        previous = next;
    }
    return levels;
}

// Cache-backed scene materials can be ID-only until their first upload.
function sceneTextureLevels(textures, size) {
    return Promise.all(textures.map(async ([id, data]) => {
        const rgba = data ?? (await textureLoader.getTexture(id)).rgba;
        return [id, textureLevels(rgba, size)];
    }));
}

function decodeActorTextures(textures = {}, size) {
    return Object.entries(textures).map(([id, data]) => [Number(id), textureLevels(data, size)]);
}

const actors = new Map();

let npcAnimLoader = new DynamicNpcAnimLoader();

let transparentTextures = new Set();
let textureLoader;

async function loadMaterials(ids) {
    const textures = {}, textureScrolls = {};
    for (const record of await Promise.all(Array.from(ids, id => textureLoader.getTexture(id)))) {
        if (!record) continue;
        textures[record.id] = record.rgba;
        if (record.scroll.some(Boolean)) textureScrolls[record.id] = record.scroll;
    }
    return {textures, textureScrolls};
}

async function readNpcModel(type, withTextures = true) {
    const model = await workerState.npcModelLoader?.getModel(type);
    if (!model) return;
    const ids = withTextures ? new Set(Object.values(model.meshes[0].materials).map(material => material[0])) : [];
    return { ...model, ...await loadMaterials(ids) };
}

async function buildNpcStaticModel(type, actor, textureSize, layers, transfer, signal) {
    const model = await readNpcModel(type);
    signal.throwIfAborted();
    if (!model) return;
    const textures = decodeActorTextures(model.textures, textureSize);
    delete model.textures;
    const result = { size: model.size, footprintSize: model.footprintSize,
        animated: model.animated, textures, textureScrolls: model.textureScrolls };
    const needsLayers = textures.some(([id]) => !layers?.has(id));
    if (!needsLayers) {
        model.layers = layers;
        Object.assign(result, buildNpcGeometry(model.meshes, model.scale, model, transparentTextures));
        transfer.push(result.geometry.buffer);
    }
    if (actor !== undefined && (model.animated || needsLayers)) actors.set(actor, model);
    transfer.push(...textures.flatMap(([, levels]) => levels.map(pixels => pixels.buffer)));
    return result;
}

async function loadSquareLocModels(square, selections, signal, residentMaterials = {}) {
    const ids = (square.modelIds ?? []).filter(id => !Object.hasOwn(residentMaterials, id));
    square.models = {};
    let next = 0;
    const loadModels = async () => {
        while (next < ids.length) {
            signal.throwIfAborted();
            const id = ids[next++];
            try {
                square.models[id] = renderMesh(await workerState.sceneBuilder.locModelLoader.getModelData(id));
            } catch (error) {
                next = ids.length;
                throw error;
            }
        }
    };
    const reads = await Promise.allSettled(Array.from({length: Math.min(ids.length, 8)}, loadModels));
    const failed = reads.find(read => read.status === "rejected");
    if (failed) throw failed.reason;
    delete square.modelIds;
    if (!selections) return;
    const textures = new Set(square.sourceTextureIds);
    const meshTextures = new Map();
    for (const {models, retexture} of selections.values()) {
        for (const id of models) {
            if (!meshTextures.has(id)) {
                meshTextures.set(id, residentMaterials[id] ??
                    new Set(Object.values(square.models[id].materials).map(face => face[0])));
            }
            for (const texture of meshTextures.get(id)) textures.add(retexture[texture] ?? texture);
        }
    }
    square.sourceTextureIds = square.textureIds.filter(id => textures.has(id));
}

async function loadSquareLocs(scene, {locUpdates, locRevision}, signal) {
    const builder = workerState.sceneBuilder;
    await builder.locTypeLoader.init(signal);
    const bytes = await builder.mapFileLoader.getLocData(...scene.square);
    signal.throwIfAborted();
    const locs = {square: scene.square, planes: scene.planes.map(({renderFlags}) => ({renderFlags, locations: []})),
        types: {}, sourceTextureIds: [], textureIds: workerState.textureIds};
    const selections = builder.decodeLocs(locs, bytes, workerState.modelIndex, locUpdates);
    const modelIds = locs.modelIds;
    const residentMaterials = Object.fromEntries(Object.entries(scene.models).map(([id, model]) =>
        [id, new Set(Object.values(model.materials).map(face => face[0]))]));
    await loadSquareLocModels(locs, selections, signal, residentMaterials);
    const materials = await textureLoader.squareMaterials(locs.sourceTextureIds);
    return {locRevision, locations: locs.planes.map(plane => plane.locations),
        minimapLocs: locs.planes.map(plane => plane.minimapLocs),
        types: locs.types, models: locs.models, modelIds, ...materials};
}

const mapBuilds = new Map();

const {readSquare, writeSquare} = createMapSquareCache();

let npcInstances;
const mapDataLoader = new SdMapDataLoader();
function createWorkerState() {
    return {actors, readNpcModel, scenePasses: 0, get npcAnimLoader() { return npcAnimLoader; }};
}
let workerState = createWorkerState();
let npcPoses = new NpcPoseJob(workerState);
let worldMapTiles;
let worldMapEpoch = 0;
let sparseDat2;
let sparseCoordinator;
const earlyDat2Chunks = new Map();

function initCache(cache, instances, textureIds, configGroups, cacheFiles) {
    sparseCoordinator?.close();
    sparseCoordinator = undefined;
    const sparse = cacheFiles?.sparse;
    const presence = sparse && new PresenceBitset(sparse.presenceBits);
    sparseDat2 = sparse && SparseDat2.from(sparse.dat2);
    for (const [index, chunk] of earlyDat2Chunks) sparseDat2?.addChunk(index, chunk);
    earlyDat2Chunks.clear();
    const store = cacheFiles && CacheSystem.fromFiles(cacheFiles.files, presence, sparseDat2).getStore();
    let js5;
    if (sparse) {
        if (sparse.fetchChannel) {
            js5 = sparseCoordinator = new WorkerJs5Coordinator(store, sparse.fetchChannel);
        } else {
            js5 = new Js5RangeClient(sparse.dat2Url, store, sparse.dat2Version);
            const persistence = new Js5Persistence(sparse.cacheName, sparse.dat2Url, sparseDat2);
            js5.readStored = (start, length) => persistence.read(start, length);
            js5.onFetched((start, bytes) => persistence.queue(start, bytes.byteLength));
        }
    }
    const fetchGroup = store && ((index, group) => CacheIndex.read(index, group, store, js5));
    initWorker(cache, instances, textureIds, configGroups, fetchGroup);
}

function initWorker(cache, instances, textureIds, configGroups, fetchGroup) {
    transparentTextures = new Set(textureIds);
    workerState = createWorkerState();
    workerState.transparentTextures = transparentTextures;
    for (const build of mapBuilds.values()) build.abort();
    actors.clear();
    npcPoses.dispose();
    npcPoses = new NpcPoseJob(workerState);
    npcInstances = instances;
    workerState.modelIndex = cache?.[7];
    const factory = cache && new Dat2CacheLoaderFactory(cache, configGroups, fetchGroup);
    const modelLoader = factory?.getModelLoader();
    workerState.npcTypeLoader = factory?.getNpcTypeLoader();
    workerState.idkTypeLoader = factory?.getIdkTypeLoader();
    const animationLoaders = factory && {
        seqFrameLoader: factory.getSeqFrameLoader(), skeletalSeqLoader: factory.getSkeletalSeqLoader(),
    };
    workerState.seqFrameLoader = animationLoaders?.seqFrameLoader;
    workerState.skeletalSeqLoader = animationLoaders?.skeletalSeqLoader;
    const configIndex = factory?.configIndex;
    workerState.floorMaterialsLoader = new GroupCache(() => loadFloorMaterials(configIndex), 1);
    const seqTypeLoader = factory?.getSeqTypeLoader();
    workerState.objTypeLoader = factory?.getObjTypeLoader();
    workerState.objModelLoader = factory && new ObjModelLoader(modelLoader);
    workerState.gfxCache = factory && new GfxCache(factory);
    workerState.sceneBuilder = cache?.[5] && new SceneBuilder(factory.getMapFileLoader(), factory.getLocTypeLoader(), new LocModelLoader(modelLoader, { ...animationLoaders, seqTypeLoader }));
    npcAnimLoader = new DynamicNpcAnimLoader(animationLoaders, transparentTextures);
    workerState.textureIds = cache?.[9]?.[0];
    workerState.playerModelLoader = cache && new PlayerModelLoader(factory.getIdkTypeLoader(), modelLoader, factory.getObjTypeLoader());
    textureLoader = factory?.getTextureLoader();
    workerState.mapElementTypeLoader = factory && new ArchiveMapElementTypeLoader(factory.configIndex);
    workerState.minimapImageRenderer = factory && new MinimapImageRenderer(factory.getLocTypeLoader(), textureLoader);
    worldMapTiles?.dispose();
    worldMapTiles = cache?.[18] && cache[19] && cache[20] ? new WorldMapTileJob(factory, workerState, worldMapEpoch) : undefined;
    workerState.npcModelLoader = cache ? new NpcModelLoader(modelLoader, factory.getNpcTypeLoader()) : undefined;
}

// The installed actor binds, sequence definitions and archive readers have
// separate lifetimes. A completed hit never enters this build scope.
function clearCache(state) {
    const builder = state.sceneBuilder;
    builder?.locModelLoader?.clearCache();
    builder?.locTypeLoader.decoded?.clear();
    state.npcModelLoader?.modelCache.entries.clear();
    state.npcModelLoader?.inheritedMovement.entries.clear();
    state.seqFrameLoader?.frameMaps.entries.clear();
    state.skeletalSeqLoader?.seqs.entries.clear();
    state.objTypeLoader?.types?.clear();
    state.npcTypeLoader?.types.entries.clear();
    state.idkTypeLoader?.types?.clear();
}

async function runSceneLoad(input, task, signal) {
    // Capture the loaders so an old cancelled job cannot clear a replacement.
    const state = {...workerState};
    globalThis.sceneProbe?.peak("model.retained", state.sceneBuilder?.locModelLoader.modelDataCache.size ?? 0);
    try {
        return await runWithSparseRetry(workerState, task, signal);
    } finally {
        if (input.locUpdate !== "loc" || input.instance) clearCache(state);
        globalThis.sceneProbe?.count("model.remaining", state.sceneBuilder?.locModelLoader.modelDataCache.size ?? 0);
    }
}

// NPC templates are requested separately from square geometry in this client.
// Resolve the current request on hits too. Never persist a session's actors.
async function refreshNpcs({scene, level, npcTypes, textureSize, layers}, instances, transfer, signal) {
    const models = new Map();
    const squareTypes = instances && new Set(
        squareNpcInstances(instances, ...scene.square, level).map(instance => instance.type));
    const types = npcTypes ?? squareTypes ?? [];

    for (const type of types) {
        signal.throwIfAborted();
        if (squareTypes && !squareTypes.has(type)) {
            models.set(type, {skipped: true});
            continue;
        }
        try {
            const model = await runWithSparseRetry(workerState, () =>
                buildNpcStaticModel(type, undefined, textureSize, layers, transfer, signal), signal);
            models.set(type, model);
        } catch (error) {
            models.set(type, { error: error.message });
        }
    }
    signal.throwIfAborted();
    return models;
}

function layerTransfers({minimapLayers = [], minimapTerrain = []}) {
    return [...minimapLayers.flatMap(layer => [layer.walls.buffer, layer.sprites.buffer]),
        ...minimapTerrain.filter(Boolean).map(terrain => terrain.buffer)];
}

function addTrackBuffers(tracks, transfer) {
    for (const {geometry} of tracks ?? []) {
        if (!geometry) continue;
        transfer.push(geometry.vertices.buffer, geometry.indices.buffer);
        if (geometry.faceBias) transfer.push(geometry.faceBias.buffer);
    }
}

function terrainTransfers(result, transfer, instance, retained) {
    transfer.push(...[result.terrainVertices, result.indices, result.floor, result.heightMapTextureData]
        .filter(Boolean).map(array => array.buffer));
    for (const data of [result.nativeScenery, result.doors?.nativeScenery]) {
        if (!data) continue;
        transfer.push(data.vertices.buffer, data.indices.buffer, data.modelTextureData.buffer);
        if (data.faceBias) transfer.push(data.faceBias.buffer);
    }
    transfer.push(
        ...layerTransfers(result),
        ...[result.tileRenderFlags, result.bridgeSurfaceFlags, result.tilePresenceByLevel,
            result.tileLocOffsetsByLevel, result.tileLocIdsByLevel, result.tileLocTypeRotByLevel, result.objSurfaceHeights,
            result.roofLocPlanes, result.roofTerrainPlanes, result.doors?.roofLocPlanes,
            result.terrainPickTileOffsets, result.terrainPickTriangles, result.terrainPickVertices, result.terrainPickPlanes]
            .flat().filter(Boolean).map(array => array.buffer),
        ...result.textures.flatMap(([, levels]) => levels.map(pixels => pixels.buffer)));
    // Instance source arrays can be reused for subsequent partial map refreshes.
    if (!instance) transfer.push(...(result.collisionDatas ?? []).map(map => map.flags.buffer));
    addTrackBuffers(result.sceneryTracks, transfer);
    if (result.resident) {
        const {terrainBorder, terrainBorderBridges, planes} = result.resident;
        transfer.push(terrainBorder.buffer, terrainBorderBridges.buffer, ...planes.map(p => p.heights.buffer));
    }
    // IDB recreates subarray aliases. Keep the arrays backing worker
    // fragments attached for subsequent edits, transfer the other buffers.
    const buffers = new Set(transfer);
    if (retained?.size) {
        buffers.delete(result.nativeScenery.vertices.buffer);
        buffers.delete(result.nativeScenery.indices.buffer);
        if (result.nativeScenery.faceBias) buffers.delete(result.nativeScenery.faceBias.buffer);
    }
    return [...buffers];
}

async function loadCompletedSquare(worker, input, signal) {
    signal.throwIfAborted();
    // Only the two narrow groups omit the terrain product.
    if (input.doorOnly || input.locOnly) {
        const {doorOnly, locOnly, ...native} = input;
        input = {...native, locUpdate: doorOnly ? "door" : "loc"};
    } else if (input.doorOnly === false && input.locOnly === false) globalThis.sceneProbe?.count("partial.full");
    const farOnly = input.farOnly && !input.locUpdate && !input.instance && !input.worldEntity &&
        !input.overrideRenderPos && !input.minimapOnly;
    if (input.farOnly) input = {...input, farOnly, roofCutawayGeometry: !farOnly && input.roofCutawayGeometry};
    const key = completedCacheKey(input);
    const state = workerState;
    const chunks = usesSceneChunks(input) ? getSceneChunkCache(state) : undefined;
    const squareId = getMapSquareId(...input.square);
    if (farOnly) globalThis.sceneProbe?.count("detail.far");
    else if (input.locUpdate !== "door") chunks?.noteLookup(squareId);
    else globalThis.sceneProbe?.count("chunk.excludedDoor");
    if (input.locUpdate) globalThis.sceneProbe?.count("partial." + input.locUpdate);
    const vars = VarManager.fromSceneryVars(input.sceneryVars);
    if (key) {
        const hit = await readSquare(key);
        signal.throwIfAborted();
        if (hit) {
            const end = globalThis.sceneProbe?.span("mesh.validation");
            const valid = validCompleted(hit, key, input);
            const matches = valid && varReadsMatch(vars, hit.reads);
            end?.();
            if (matches) {
                globalThis.sceneProbe?.count("mesh.accepted");
                const {data, resident, reads, sceneryKey} = hit;
                const transfer = [];
                data.npcModels = await refreshNpcs({...input, scene: resident, layers: input.textureIdIndexMap},
                    npcInstances, transfer, signal);
                signal.throwIfAborted();
                chunks.restore(squareId, hit.chunks, data.nativeScenery);
                dropLoadedTextures(data, input.loadedTextureIds);
                Object.assign(data, {resident, reads, sceneryKey});
                return {result: data, transfer: terrainTransfers(data, transfer, false, hit.chunks)};
            }
            globalThis.sceneProbe?.count(valid ? "mesh.selectorMismatch" : "mesh.invalid");
            if (valid && !chunks.chunksOf(squareId)) chunks.restore(squareId, hit.chunks, hit.data.nativeScenery);
        }
    } else if (globalThis.sceneProbe) {
        globalThis.sceneProbe.count("mesh.ineligible");
        globalThis.sceneProbe.count("eligibility." + completedExclusion(input));
    }

    // Revisit after eviction. The base record can supply candidates but
    // never a completed hit for a modified square. Compare after lighting.
    if (chunks && !key && !chunks.chunksOf(squareId)) {
        const seed = fragmentCacheKey(input);
        if (seed) {
            const entry = await readSquare(seed, true);
            signal.throwIfAborted();
            if (entry && validCompleted(entry, seed, input))
                chunks.restore(squareId, entry.chunks, entry.data.nativeScenery);
            else if (entry) globalThis.sceneProbe?.count("seed.invalid");
        } else globalThis.sceneProbe?.count("seed.ineligible");
    }

    // Only the integrated job owns this attempt. Wait for every consumer
    // before dropping the grid, even when a later step rejects or is aborted.
    return runSceneLoad(input, () => buildCompletedSquare(worker, input, key, signal, state), signal);
}

async function buildCompletedSquare(worker, input, key, signal, state) {
    const attempt = {input, key, state};
    try {
        globalThis.sceneProbe?.count("source.build");
        if (input.locUpdate) globalThis.sceneProbe?.count("partial.compactSource");
        const end = globalThis.sceneProbe?.span("sourcePrepare");
        const source = await worker.load("square", input, signal, attempt);
        signal.throwIfAborted();
        const scene = source.result;
        if (input.minimapOnly) {
            const level = input.minimapLevel ?? input.level;
            if (!Number.isInteger(level) || level < 0 || level > 3) throw new Error("Invalid minimap floor");
            end?.();
            const result = await loadMinimapData(workerState, {scene, level, neighbors: [], minimapVars: input.sceneryVars},
                true, signal, attempt.scene);
            return {result, transfer: layerTransfers(result)};
        }
        const terrain = createTerrainInput({...input, scene, plane: attempt.plane ?? scene.planes[input.level], neighbors: [],
            edgeChanged: !input.locUpdate, minimapVars: input.sceneryVars, layers: input.loadedTextureIds,
            assignMaterial: id => input.textureIdIndexMap.get(id)});
        if (scene.incomplete) attempt.key = undefined;
        if (!input.locUpdate) attempt.resident = residentSquare(scene);
        end?.();
        const reply = await worker.load("terrain", terrain, signal, attempt);
        if (input.locUpdate) reply.result.textureScrolls = scene.textureScrolls;
        if (!scene.incomplete && attempt.scene?.unmatched?.size) {
            reply.result.unmatchedRemovals = [...attempt.scene.unmatched];
            globalThis.sceneProbe?.count("edit.unmatched", attempt.scene.unmatched.size);
        }
        return reply;
    } finally {
        if (attempt.endLifetime) {
            attempt.endLifetime();
            globalThis.sceneProbe.count("sharedBuild.released");
        }
        attempt.scene = attempt.plane = undefined;
    }
}

export const renderDataWorker = {
    setPerformancePolicy(policy) {
        setMapSquareCacheLimit(policy.mapSquareCacheLimit);
        setSceneChunkCacheLimits(policy.sceneChunkMaxSquares, policy.sceneChunkMaxBytes);
    },
    cancelLoad(id) { mapBuilds.get(id)?.abort(); },
    cancelWorldMapTiles(epoch) {
        worldMapEpoch = epoch;
        worldMapTiles?.cancel(epoch);
    },
    setVars(vars) { worldMapTiles?.setVars(vars); },
    async loadWorldMapTile(input) {
        const tile = await worldMapTiles?.load(input);
        return tile && {result: tile, transfer: [tile.pixels.buffer]};
    },
    initCache(cache, instances, textureIds, configGroups, fetchGroup) {
        initWorker(cache, instances, textureIds, configGroups, fetchGroup);
    },
    setNpcInstances(instances) { npcInstances = instances; },

    async loadNpcPose(payload) {
        const result = await npcPoses.load(payload);
        return {result, transfer: Array.isArray(result) ? result.map(([, geometry]) => geometry.buffer) : []};
    },

    async load(operation, payload, signal, ordinary) {
        if (operation === "map") return loadCompletedSquare(this, payload, signal);
        if (!ordinary && ["minimap", "instance-terrain", "terrain", "square", "scenery-animations"].includes(operation)) {
            return runSceneLoad(payload, () => this.loadProduct(operation, payload, signal), signal);
        }
        return this.loadProduct(operation, payload, signal, ordinary);
    },

    async loadProduct(operation, payload, signal, ordinary) {
        let result;
        let transfer = [];
        if (operation === "default-avatar") {
            result = [await workerState.playerModelLoader.buildStaticModelFromEquipment("default")];
        } else if (operation === "ground-item") {
            const loader = workerState.objTypeLoader;
            const obj = await loader?.load(payload.id);
            const form = await obj?.getCountObj(loader, payload.quantity);
            const model = form && await workerState.objModelLoader.getModel(form);
            signal.throwIfAborted();
            if (model) {
                const {geometry, faceBias, opaqueEnd, textureIds} = buildGroundItemGeometry(model, transparentTextures);
                const {textures, textureScrolls} = await loadMaterials(textureIds);
                const decoded = decodeActorTextures(textures, payload.textureSize);
                result = {geometry, faceBias, opaqueEnd, textures: decoded, textureScrolls};
                transfer = [geometry.buffer, ...decoded.flatMap(([, levels]) => levels.map(pixels => pixels.buffer))];
                if (faceBias) transfer.push(faceBias.buffer);
            }
        } else if (operation === "spot-animation") {
            result = await workerState.gfxCache?.load(payload.id);
            signal.throwIfAborted();
            if (result) {
                const ids = new Set(Object.values(result.rest.materials).map(([id]) => id));
                const { textures, textureScrolls } = await loadMaterials(ids);
                result.textures = decodeActorTextures(textures, payload.textureSize);
                result.textureScrolls = textureScrolls;
                transfer = result.textures.flatMap(([, levels]) => levels.map(pixels => pixels.buffer));
            }
        } else if (operation === "minimap") {
            result = await runWithSparseRetry(workerState, async () => {
                await workerState.sceneBuilder.locTypeLoader.init(signal);
                return loadMinimap(workerState, payload, signal);
            }, signal);
            transfer = [result.layer.walls.buffer, result.layer.sprites.buffer, result.terrain.buffer];
        } else if (operation === "instance-terrain") {
            if (!workerState.sceneBuilder) throw new Error("Instance terrain requires cache-backed scene data.");
            const state = {...workerState, floorMaterials: await workerState.floorMaterialsLoader.get(0)};
            signal.throwIfAborted();
            const scene = await mapDataLoader.load(state, payload, signal);
            globalThis.sceneProbe?.count(payload.worldEntity ? "chunk.excludedDeck" : "chunk.excludedInstance");
            const projected = await projectInstance(scene, payload, signal, textureLoader, transparentTextures, state.floorMaterials);
            if (payload.worldEntity) {
                // Keep the deck's source and geometry in one worker job. Requeuing
                // between stages lets unrelated mainland builds delay the reveal.
                const squares = projected, mapData = new Map(), borderScenery = new WeakMap();
                const {level, sceneryVars, textureIdIndexMap, textureSize, smoothTerrain,
                    minimizeDrawCalls, roofCutawayGeometry, loadedTextureIds} = payload;
                for (const [key, square] of squares) {
                    if (!square.hasTemplate) continue;
                    const {plane} = resolveScenery(square, level, sceneryVars);
                    const input = createTerrainInput({
                        key, scene: square, plane, level, neighbors: mapNeighbors(square.square, squares),
                        edgeChanged: true, borderScenery, smoothTerrain, minimizeDrawCalls, roofCutawayGeometry,
                        textureIdIndexMap, textureSize, layers: loadedTextureIds, assignMaterial: id => textureIdIndexMap.get(id),
                        instance: true, worldEntity: true, allPlanes: true, npcTypes: [],
                    });
                    const geometry = await this.load("terrain", input, signal);
                    mapData.set(key, geometry.result);
                    transfer.push(...geometry.transfer);
                }
                result = {squares, mapData};
            } else {
                // One projection, one indexed product. Live templates never enter
                // the ordinary square cache or queue another worker operation.
                const {level, locUpdate, textureIdIndexMap, loadedTextureIds, textureSize} = payload;
                const input = createTerrainInput({
                    ...payload, scene: projected, plane: projected.planes[level], neighbors: [],
                    edgeChanged: !locUpdate, layers: loadedTextureIds, assignMaterial: id => textureIdIndexMap.get(id),
                    instance: true, allPlanes: true, npcTypes: [],
                });
                const data = await new BuildSteps(signal).run(
                    mapDataLoader.buildGeometrySteps(input, signal, transparentTextures, undefined, state));
                data.collisionDatas = projected.collisionDatas;
                if (!locUpdate) data.heightMapTextureData = mapDataLoader.buildHeightMapTexture(input);
                delete data.floor;
                data.textures = await sceneTextureLevels(input.textures, textureSize);
                signal.throwIfAborted();
                const minimapMap = await runWithSparseRetry(workerState,
                    () => loadInstanceMinimapData(workerState, scene, payload), signal);
                const {square, baseX, baseZ, size, planes, locAnimations, textureScrolls} = projected;
                const source = {square, baseX, baseZ, size};
                if (!locUpdate) source.planes = planes.map(({heights, renderFlags}) => ({heights, renderFlags}));
                result = {source, data, minimapMap, locAnimations, textureScrolls};
                for (const plane of source.planes ?? []) transfer.push(plane.heights.buffer);
                for (const track of locAnimations ?? []) {
                    if (track.packed) transfer.push(track.packed.vertices.buffer);
                    if (track.packed?.faceBias) transfer.push(track.packed.faceBias.buffer);
                }
                for (const map of data.collisionDatas) transfer.push(map.flags.buffer);
                transfer.push(...layerTransfers(minimapMap));
                transfer = terrainTransfers(data, transfer, true);
            }
        } else if (operation === "terrain") {
            const state = ordinary?.state ?? workerState;
            const {locSourceUpdate} = payload;
            let locSource, sceneryKey, selectorReads;
            if (locSourceUpdate) {
                locSource = await runWithSparseRetry(workerState,
                    () => loadSquareLocs(payload.scene, locSourceUpdate, signal), signal);
                const scene = applySquareLocs(payload.scene, locSource);
                const {result: {plane, variantKey}, reads} = recordVarReads(
                    VarManager.fromSceneryVars(locSourceUpdate.sceneryVars), tracked =>
                        resolveScenery(scene, payload.level, locSourceUpdate.sceneryVars,
                            locSourceUpdate.locUpdates.locAnimationOverrides, payload.allPlanes, tracked));
                selectorReads = reads;
                scene.planes[payload.level] = {...plane, locPlacements: scene.planes[payload.level].locations};
                sceneryKey = variantKey;
                for (const [key, data] of Object.entries(locSource.textures)) {
                    const id = Number(key);
                    if (!payload.layers.has(id)) continue;
                    if (!locSourceUpdate.loadedTextureIds.has(id)) payload.textures.push([id, data]);
                }
                for (const key of Object.keys(locSource.textureScrolls)) {
                    const layer = payload.layers.get(Number(key));
                    if (layer !== undefined) payload.scrollingLayers.add(layer);
                }
                payload = {...payload, scene};
            }
            const { scene, level, textures, textureSize, heightMapSquares, source, locUpdate } = payload;
            const instances = locUpdate ? undefined : npcInstances;
            const squareId = getMapSquareId(...scene.square);
            let key = ordinary?.key;
            if (!ordinary && !payload.farOnly && isCacheable(payload)) {
                try {
                    key = await terrainCacheKey(payload);
                } catch {
                    // Exported scenes can lack Web Crypto in insecure contexts.
                }
                if (!key) globalThis.sceneProbe?.count("mesh.keyFailed");
                const hit = key && await readSquare(key);
                signal.throwIfAborted();
                if (hit && varReadsMatch(VarManager.fromSceneryVars(payload.minimapVars ?? {}), hit.reads)) {
                    globalThis.sceneProbe?.count("mesh.accepted");
                    getSceneChunkCache(state).restore(squareId, hit.chunks, hit.data.nativeScenery);
                    result = hit.data;
                    // Export keys omit surface materials. Recreate a missing height map
                    // only when the renderer needs a new one.
                    if (!heightMapSquares) result.heightMapTextureData = new Int16Array(0);
                    else result.heightMapTextureData ??= mapDataLoader.buildHeightMapTexture(payload);
                    result.npcModels = await refreshNpcs(payload, instances, [], signal);
                    dropLoadedTextures(result, payload.loadedTextureIds);
                    // Restored chunks alias the packed buffers until the next edit.
                    transfer.push(...layerTransfers(result));
                    return {result, transfer};
                }
                if (hit) globalThis.sceneProbe?.count("mesh.selectorMismatch");
            } else if (!ordinary) globalThis.sceneProbe?.count("mesh.ineligible");
            signal.throwIfAborted();
            if (!ordinary && payload.sceneLocUpdates && locUpdate !== "door" &&
                scene.planes.some(plane => plane.locations.some(([id, , , shape]) => {
                    const type = scene.types[id];
                    return type && scenerySharesNormals(type, shape);
                }))) {
                const endBorders = globalThis.sceneProbe?.span("borders");
                const border = await runWithSparseRetry(workerState, async () => {
                    const builder = workerState.sceneBuilder;
                    await builder.locTypeLoader.init(signal);
                    const result = await builder.buildLocBorders(scene, payload.sceneLocUpdates, workerState.modelIndex, signal);
                    await loadSquareLocModels(result, undefined, signal);
                    return result;
                }, signal);
                scene.normalBorders = [border];
                endBorders?.();
            }
            let tracks;
            if (ordinary && !payload.farOnly && locUpdate !== "door") {
                const end = globalThis.sceneProbe?.span("animation");
                tracks = await mapDataLoader.prepareAnimations(workerState, payload, signal, ordinary.scene);
                end?.();
            }
            const endGeometry = globalThis.sceneProbe?.span("geometry");
            result = await runWithSparseRetry(workerState,
                () => new BuildSteps(signal).run(mapDataLoader.buildGeometrySteps(payload, signal, transparentTextures, ordinary?.scene, state)), signal);
            endGeometry?.();
            if (ordinary) {
                // The worker transfers only the finished masks, after all consumers and cache writes.
                const endCollision = globalThis.sceneProbe?.span("collision");
                result.collisionDatas = ordinary.scene.collisionMaps;
                globalThis.sceneProbe?.count("collision.shared");
                endCollision?.();
            } else if (scene.terrainBorderRenderFlags) {
                const endCollision = globalThis.sceneProbe?.span("collision");
                result.collisionDatas = await runWithSparseRetry(workerState, async () => {
                    const builder = workerState.sceneBuilder;
                    await builder.locTypeLoader.init(signal);
                    return builder.buildSquareCollision(scene, payload.sceneLocUpdates ?? {}, signal);
                }, signal);
                endCollision?.();
            } else result.collisionDatas = scene.collisionDatas;
            if (heightMapSquares || (key && scene.terrainBorder)) {
                result.heightMapTextureData = mapDataLoader.buildHeightMapTexture(payload);
            }
            // The dedicated picker already owns all terrain triangles.
            if (result.terrainPickTileOffsets) delete result.floor;
            // TSPS persists the finished square, including its animated loc groups.
            if (!payload.instance && result.animatedLocations?.length && !result.sceneryTracks) {
                result.sceneryTracks = tracks
                    ? result.animatedLocations.flatMap(range => (tracks.get(range.index) ?? []).map(track => ({...track, ...range})))
                    : await mapDataLoader.sceneryAnimations(workerState, payload, result.animatedLocations, signal);
            }
            const minimapTerrainMissing = !payload.instance && !locUpdate &&
                (!result.minimapTerrain?.[level] || result.minimapPalette?.[level] !== getPaletteBrightness());
            if (!payload.farOnly && !payload.instance &&
                (!result.minimapIcons || minimapTerrainMissing) && workerState.sceneBuilder) {
                Object.assign(result, await runWithSparseRetry(workerState,
                    () => loadMinimapData(workerState, payload, minimapTerrainMissing, signal, ordinary?.scene), signal));
                signal.throwIfAborted();
            }
            // A cacheable build must include every material, even if this
            // renderer has already uploaded it. Filter only after the IDB clone.
            const required = key ? textures : textures.filter(([id]) => !payload.loadedTextureIds?.has(id));
            const endMaterials = globalThis.sceneProbe?.span("materials");
            result.textures = await sceneTextureLevels(required, textureSize);
            endMaterials?.();
            signal.throwIfAborted();
            const npcModels = payload.farOnly ? new Map() : await refreshNpcs(payload, instances, transfer, signal);
            const complete = ![...npcModels.values()].some(model => !model || model.error);
            if (ordinary) {
                result.iconReads = result.reads ?? [];
                result.reads = [...ordinary.reads, ...result.iconReads];
                if (ordinary.resident) result.resident = ordinary.resident;
                result.sceneryKey = ordinary.sceneryKey;
            }
            if (key && shouldStore(complete, result)) {
                const chunks = getSceneChunkCache(state).geometryView(squareId,
                    result.nativeScenery?.vertices, result.nativeScenery?.indices, result.nativeScenery?.faceBias);
                const {reads = [], heightMapTextureData, resident, sceneryKey, ...data} = result;
                if (source || ordinary) data.heightMapTextureData = heightMapTextureData;
                if (ordinary) {
                    const entry = completedRecord({key, data, reads, chunks, resident, sceneryKey});
                    if (validCompleted(entry, key, ordinary.input)) await writeSquare(key, entry, signal);
                    else globalThis.sceneProbe?.count("mesh.incompleteRecord");
                } else await writeSquare(key, {data, reads, chunks}, signal);
                signal.throwIfAborted();
            } else if (key) globalThis.sceneProbe?.count(complete ? "mesh.incompleteAnimation" : "mesh.incompleteNpc");
            if (key) dropLoadedTextures(result, payload.loadedTextureIds);
            result.npcModels = npcModels;
            if (!heightMapSquares) result.heightMapTextureData = new Int16Array(0);
            transfer = terrainTransfers(result, transfer, payload.instance);
            if (locSource) Object.assign(result, {locSource, sceneryKey, iconReads: result.reads,
                reads: [...selectorReads, ...(result.reads ?? [])]});
        } else if (operation === "scenery-animations") {
            result = await mapDataLoader.sceneryAnimations(workerState, payload, payload.locations, signal);
            addTrackBuffers(result, transfer);
            transfer = [...new Set(transfer)];
        } else if (operation === "worn-player" || operation === "npc-model") {
            const { equipment, textureSize } = payload;

            let model;
            try {
                const npcType = operation === "npc-model" ? payload.type : equipment.match(/^npc-(\d+)$/)?.[1];
                if (npcType !== undefined) {
                    model = await readNpcModel(npcType);
                    if (!model) return;
                } else {
                    if (!workerState.playerModelLoader) return;
                    const mesh = await workerState.playerModelLoader.buildStaticModelFromEquipment(equipment);
                    signal.throwIfAborted();
                    const ids = new Set(Object.values(mesh.materials).map(material => material[0]));
                    model = {meshes: [mesh], ...await loadMaterials(ids)};
                }
                if (signal.aborted) return;
            } catch (error) {
                if (signal.aborted) return;
                throw error;
            }
            const { meshes, textures, textureScrolls } = model;
            const decoded = decodeActorTextures(textures, textureSize);
            result = { meshes, textures: decoded, textureScrolls, scale: model.scale,
                ambient: model.ambient, contrast: model.contrast };
            transfer = decoded.flatMap(([, levels]) => levels.map(pixels => pixels.buffer));
        } else if (operation === "forget-actor") {
            actors.delete(payload);
        } else if (operation === "npc") {
            const { type, actor } = payload;
            result = await buildNpcStaticModel(type, actor, payload.textureSize, payload.layers, transfer, signal);
        } else if (operation === "npc-geometry") {
            const model = actors.get(payload.actor) ?? await readNpcModel(payload.type, false);
            if (!model) throw new Error("NPC bind model is unavailable.");
            model.layers = payload.layers;
            result = buildNpcGeometry(model.meshes, model.scale, model, transparentTextures);
            transfer = [result.geometry.buffer];
            if (!model.animated) actors.delete(payload.actor);
        } else if (operation === "square") {
            const { url, required } = payload;
            const updates = payload.locUpdates;
            const key = !ordinary && isCacheable(payload) && workerState.sceneBuilder && cacheKey(payload);
            if (!ordinary && !key) globalThis.sceneProbe?.count("source.ineligible");

            try {
                if (key) {
                    result = (await readSquare(key))?.data;
                    signal.throwIfAborted();
                    if (result) {
                        result.sourceCacheKey = key;
                        return {result, transfer};
                    }
                }
                if (payload.square) {
                    result = await mapDataLoader.load(workerState, {mapX: payload.square[0], mapY: payload.square[1],
                        ordinary}, signal);
                } else {
                    const response = await fetch(url, {signal});
                    if (response.ok) {
                        result = await response.json();
                        delete result?.sourceCacheKey;
                    } else if (required || response.status !== 404) throw new Error("Scene assets are unavailable.");
                }
                if (result) {
                    if (result.workerTerrain) {
                        const materials = await workerState.floorMaterialsLoader.get(0);
                        await workerState.sceneBuilder.buildSquareTerrain(result, materials, signal);
                        delete result.workerTerrain;
                    } else if (result.planes?.[0]?.underlayRows) {
                        const materials = await workerState.floorMaterialsLoader.get(0);
                        signal.throwIfAborted();
                        workerState.sceneBuilder.blendSquareUnderlays(result, materials.components);
                    }
                    let selections;
                    if (result.workerLocs) {
                        const builder = workerState.sceneBuilder;
                        await builder.locTypeLoader.init(signal);
                        const data = await builder.mapFileLoader.getLocData(...result.square);
                        signal.throwIfAborted();
                        selections = builder.decodeLocs(result, data, workerState.modelIndex, updates);
                        if (result.workerShadows) {
                            const endShadows = globalThis.sceneProbe?.span("shadows");
                            await builder.buildSquareShadows(result, signal);
                            endShadows?.();
                            delete result.workerShadows;
                        }
                        delete result.workerLocs;
                    }
                    if (result.modelIds) await loadSquareLocModels(result, selections, signal);
                    if (result.sourceTextureIds && !ordinary?.input.minimapOnly) {
                        const ids = result.sourceTextureIds;
                        Object.assign(result, payload.embedTextures ? await loadMaterials(ids) : await textureLoader.squareMaterials(ids));
                        delete result.sourceTextureIds;
                    }
                }
                if (key && result && !signal.aborted) {
                    result.sourceCacheKey = key;
                    await writeSquare(key, {data: result}, signal);
                }
                if (signal.aborted) return;
            } catch (error) {
                if (signal.aborted) return;
                throw error;
            }
        } else {
            throw new Error("Unknown scene worker operation.");
        }
        return {result, transfer};
    },
};

if (typeof self !== "undefined") self.onmessage = async ({data: {id, operation, payload}}) => {
    if (operation === "cancelLoad") return renderDataWorker.cancelLoad(id);
    globalThis.sceneProbe?.receive(id, operation);
    try {
        let reply;
        switch (operation) {
            case "setPaletteBrightness": setPaletteBrightness(payload); break;
            case "setPerformancePolicy": renderDataWorker.setPerformancePolicy(payload); break;
            case "initCache":
                worldMapEpoch = payload.worldMapEpoch;
                initCache(payload.cache, payload.npcInstances, payload.transparentTextureIds, payload.configGroups, payload.cacheFiles);
                break;
            case "addCacheChunk":
                if (sparseDat2) sparseDat2.addChunk(payload.index, payload.chunk);
                else earlyDat2Chunks.set(payload.index, payload.chunk);
                sparseCoordinator?.recheck();
                break;
            case "setNpcInstances": renderDataWorker.setNpcInstances(payload); break;
            case "cancelWorldMapTiles": renderDataWorker.cancelWorldMapTiles(payload); break;
            case "setVars": renderDataWorker.setVars(payload); break;
            case "loadWorldMapTile": reply = await renderDataWorker.loadWorldMapTile(payload); break;
            case "loadNpcPose": reply = await renderDataWorker.loadNpcPose(payload); break;
            case "load": {
                const controller = new AbortController();
                mapBuilds.set(id, controller);
                reply = await renderDataWorker.load(payload.loader, payload.input, controller.signal);
                controller.signal.throwIfAborted();
                break;
            }
            default: throw new Error("Unknown render worker operation.");
        }
        const message = {id, result: reply?.result};
        if (globalThis.sceneProbe) message.probe = globalThis.sceneProbe.reply(id, reply);
        self.postMessage(message, reply?.transfer ?? []);
    } catch (error) {
        const message = {id, error: error.message};
        if (globalThis.sceneProbe) message.probe = globalThis.sceneProbe.reply(id, undefined, true);
        self.postMessage(message);
    } finally {
        if (operation === "load") mapBuilds.delete(id);
    }
};
