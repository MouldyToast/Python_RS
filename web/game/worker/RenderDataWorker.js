import { getPaletteBrightness, setPaletteBrightness } from "../../rs/util/ColorUtil.js";
import { getMapSquareId } from "../../rs/map/MapFileIndex.js";
import { GraphicsDefaults } from "../../rs/config/defaults/GraphicsDefaults.js";
import { ArchiveMapElementTypeLoader } from "../../rs/config/meltype/MapElementTypeLoader.js";
import {MinimapImageRenderer} from "../../rs/map/MinimapImageRenderer.js";
import {SpriteLoader} from "../../rs/sprite/SpriteLoader.js";
import { ObjModelLoader } from "../../rs/config/objtype/ObjModelLoader.js";
import { buildGroundItemGeometry } from "../../render/ground/GroundItemMeshBuilder.js";
import { BuildSteps } from "../../common/utils/BuildSteps.js";
import { scenerySequence } from "../../rs/scene/LocPacketAnimation.js";
import { wallDecorationOffset } from "../../rs/scene/WallDecorationOffset.js";
import { TILE_FLAG_BRIDGE } from "../scene/TileRenderFlags.js";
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
import { SceneBuffer, buildNpcGeometry } from "../../render/buffer/SceneBuffer.js";
import { SCENE_BORDER_SIZE, makeGeometry, sceneryOrientations, loadInstanceMinimapData, loadMinimap, loadMinimapData, loadOrdinaryLocTrack, SdMapDataLoader, applySquareLocs, instanceTerrainSquares, squareNpcInstances, scrollingGeometryBounds } from "../../render/loader/SdMapDataLoader.js";
import { createTerrainInput, mapNeighbors } from "../../render/loader/SdMapLoaderInput.js";
import { resolveScenery, squareHeight } from "../../scene_geometry.js";
import { SceneChunkCache, setSceneChunkCacheLimits } from "../../render/loader/SceneChunkCache.js";
import { VarManager } from "../../rs/config/vartype/VarManager.js";
import { isCacheable, varReadsMatch, cacheKey, createMapSquareCache, setMapSquareCacheLimit, terrainCacheKey } from "./MapSquareCache.js";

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

function decodeActorTextures(textures = {}, size) {
    return Object.entries(textures).map(([id, data]) => [Number(id), textureLevels(data, size)]);
}

const actors = new Map();

let npcAnimLoader = new DynamicNpcAnimLoader();

let squareModels;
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

const sceneryTracks = new Map();

function readSceneryTrack(id, shape, orientation, source) {
    const modelShape = shape === 11 ? 10 : shape >= 5 && shape <= 8 ? 4 : shape;
    const key = [id, modelShape, orientation, source.seqId, source.seqRandomStart].join(",");
    if (sceneryTracks.has(key)) return sceneryTracks.get(key);
    const request = loadOrdinaryLocTrack(workerState.sceneBuilder, id, modelShape,
        orientation, source.seqId, source.seqRandomStart).catch(error => {
        if (sceneryTracks.get(key) === request) sceneryTracks.delete(key);
        throw error;
    });
    sceneryTracks.set(key, request);
    if (sceneryTracks.size > 16) sceneryTracks.delete(sceneryTracks.keys().next().value);
    return request;
}

async function sceneryAnimations({scene, level, layers, heights, locations, scrollingLayers, residentAnimations}, signal) {
    const [x, z] = scene.square.map(value => value * 64);
    const height = (u, v, mapLevel = level) => squareHeight(heights, mapLevel, x + u, z + v, scene);
    const tracks = [];
    const groups = new Map();
    const locTypes = workerState.sceneBuilder?.locTypeLoader;
    if (!locTypes) return tracks;
    await locTypes.init();
    const flat = () => 0;
    const walls = new Map();
    for (const [id, x, z, shape, , , placed = id, plane = level] of scene.planes[level].locations) {
        if (shape <= 3) walls.set((plane * 64 + x) * 64 + z, scene.types[placed]?.decorDisplacement ?? 16);
    }
    // The shader samples interpolated heights inside the square's six-tile border.
    // Enclose every corner contributing to any pose before frustum culling.
    function placedBounds(model, offset, plane) {
        const min = model.min.map((v, axis) => v + offset[axis]);
        const max = model.max.map((v, axis) => v + offset[axis]);
        if (plane !== undefined) {
            let low = Infinity, high = -Infinity;
            const clampTile = v => Math.max(-SCENE_BORDER_SIZE, Math.min(63 + SCENE_BORDER_SIZE, v));
            for (let u = clampTile(Math.floor(min[0] + 32)); u <= clampTile(Math.ceil(max[0] + 32)); u++) {
                for (let v = clampTile(Math.floor(min[2] + 32)); v <= clampTile(Math.ceil(max[2] + 32)); v++) {
                    const h = Math.trunc(height(u, v, plane) * 16) / 16;
                    low = Math.min(low, h);
                    high = Math.max(high, h);
                }
            }
            min[1] += low;
            max[1] += high;
        }
        return {min, max};
    }
    for (const range of locations) {
        signal?.throwIfAborted();
        const { index } = range;
        const [id, tileX, tileZ, shape, angle, models, baseId = id, mapLevel = level, seqOverride] = scene.planes[level].locations[index];
        const type = scene.types[id];
        const placed = scene.types[baseId];
        const [sizeX, sizeZ] = angle & 1 ? [placed.length, placed.width] : [placed.width, placed.length];
        const displacement = walls.get((mapLevel * 64 + tileX) * 64 + tileZ) ?? 16;
        const [dx, dz] = wallDecorationOffset(shape, angle, displacement);
        const flags = scene.planes[1]?.renderFlags?.[tileX * 64 + tileZ];
        const x = (tileX << 7) + ((sizeX ?? 1) << 6), y = (tileZ << 7) + ((sizeZ ?? 1) << 6);
        const locAnimated = {id, x: x + dx, y: y + dz,
            level: Math.max(0, mapLevel - Number(!!(flags & TILE_FLAG_BRIDGE))), frame: 0};
        const locsAnimated = shape === 8 ? [locAnimated, {...locAnimated, x, y}] : [locAnimated];
        const orientations = sceneryOrientations(shape, angle);
        const source = scenerySequence(baseId, shape, type, placed, seqOverride);
        const preparedOrigin = source.prepared ? {tileX, tileY: tileZ, shape, rotation: angle, locId: baseId} : undefined;
        const key = [baseId, tileX, tileZ, shape, angle, mapLevel, source.seqId].join(",");
        const vertexGround = locTypes.load(baseId)?.contourGroundType > 0;
        const groundPlane = vertexGround ? mapLevel : undefined;
        const buildHeight = vertexGround ? flat : height;
        const groupKey = [id, shape, angle, source.seqId, vertexGround, ...models].join(",");
        const geometryKey = [key, id, displacement, vertexGround, ...models].join(",");
        if (residentAnimations?.has(geometryKey)) {
            tracks.push({...range, key, geometryKey, resident: true});
            continue;
        }
        const group = groups.get(groupKey);
        if (group) {
            const rest = makeGeometry(scene, level, layers, buildHeight, index, null, transparentTextures, vertexGround);
            if (!rest.bounds) continue;
            const offset = rest.bounds.min.map((value, axis) => value - group.origin[axis]);
            const bounds = placedBounds(group.bounds, offset, groundPlane);
            const {skeletal, seqId} = group.track.locsAnimated[0];
            tracks.push({...group.track, ...range, bounds, offset, groundPlane, key, geometryKey,
                locsAnimated: locsAnimated.map(loc => ({...loc, skeletal, seqId})), randomStart: source.seqRandomStart, preparedOrigin});
            continue;
        }
        const requestTrack = orientation => readSceneryTrack(id, shape, orientation, source).catch(() => null);
        const track = await requestTrack(orientations[0]);
        if (!track || track.seqId !== source.seqId) continue;
        const { durations, loopStart, looping, seqRandomStart } = track;
        const { poseIndices = durations.map((_, frame) => frame) } = track;
        if (!durations.length || poseIndices.length !== durations.length ||
            poseIndices.some(pose => !Number.isInteger(pose) || pose < 0 || pose >= track.poses.length) ||
            durations.some(duration => !Number.isFinite(duration) || duration <= 0) ||
            !Number.isInteger(loopStart) || loopStart < 0 || loopStart >= durations.length) continue;

        const orientationTracks = await Promise.all(orientations.map((orientation, i) =>
            i === 0 ? track : requestTrack(orientation)));
        if (orientationTracks.some(other => !other || other.seqId !== track.seqId ||
            other.poses.length !== track.poses.length ||
            models.length !== other.modelIds.length || models.some((model, i) => model !== other.modelIds[i]))) continue;
        const decoded = orientationTracks.map(other => other.poses);
        if (decoded.some(poses => poses.some(pose => pose.length !== models.length ||
            pose.some((vertices, i) => vertices.length !== scene.models[models[i]].vertices.length)))) continue;

        const rest = makeGeometry(scene, level, layers, buildHeight, index, null, transparentTextures, vertexGround);
        if (!rest.bounds) continue;
        const frames = track.poses.map((_, poseIndex) => {
            const poses = new Map(orientations.map((orientation, i) => [orientation, {
                prepared: true, oriented: true, vertices: decoded[i][poseIndex], faceColors: orientationTracks[i].faceColors?.[poseIndex],
                faceOpacities: orientationTracks[i].faceOpacities?.[poseIndex],
                faceUvs: orientationTracks[i].faceUvs,
            }]));
            return makeGeometry(scene, level, layers, buildHeight, index, poses, transparentTextures, vertexGround);
        });
        // Every pose, including the static fallback, must remain visible at the frustum edge.
        const origin = rest.bounds.min.slice();
        const bounds = rest.bounds;
        for (const frame of frames) {
            if (!frame.bounds) continue;
            for (let axis = 0; axis < 3; axis++) {
                bounds.min[axis] = Math.min(bounds.min[axis], frame.bounds.min[axis]);
                bounds.max[axis] = Math.max(bounds.max[axis], frame.bounds.max[axis]);
            }
        }
        tracks.push({ ...range, durations, loopStart, looping, poseIndices, randomStart: seqRandomStart, groundPlane, preparedOrigin,
            locsAnimated: locsAnimated.map(loc => ({...loc, skeletal: track.skeletal, seqId: track.seqId})),
            bounds: placedBounds(bounds, [0, 0, 0], groundPlane),
            geometry: SceneBuffer.indexAnimationFrames([...frames, rest]),
            usesScrollingTexture: scrollingGeometryBounds(rest.geometry, scrollingLayers) !== null,
            key, geometryKey, offset: [0, 0, 0],
        });
        groups.set(groupKey, {origin, bounds, track: tracks.at(-1)});
    }
    return tracks;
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
                square.models[id] = await squareModels.get(id);
            } catch (error) {
                next = ids.length;
                throw error;
            }
        }
    };
    await Promise.all(Array.from({length: Math.min(ids.length, 8)}, loadModels));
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

const mapSquareCache = createMapSquareCache();

let npcInstances;
const mapDataLoader = new SdMapDataLoader();
const workerState = {actors, readNpcModel, scenePasses: 0,
    get npcAnimLoader() { return npcAnimLoader; }};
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
    workerState.transparentTextures = transparentTextures;
    for (const build of mapBuilds.values()) build.abort();
    actors.clear();
    npcPoses.dispose();
    npcPoses = new NpcPoseJob(workerState);
    sceneryTracks.clear();
    mapDataLoader.sceneChunkCache = new SceneChunkCache();
    npcInstances = instances;
    workerState.modelIndex = cache?.[7];
    const factory = cache && new Dat2CacheLoaderFactory(cache, configGroups, fetchGroup);
    const modelLoader = factory?.getModelLoader();
    squareModels = cache && new GroupCache(async id => {
        const model = await modelLoader.getModel(id);
        if (!model) throw new Error("Missing square model " + id);
        return renderMesh(model);
    }, 512);
    const animationLoaders = factory && {
        seqFrameLoader: factory.getSeqFrameLoader(), skeletalSeqLoader: factory.getSkeletalSeqLoader(),
    };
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
    workerState.minimapImageRenderer = factory && new MinimapImageRenderer(factory.getLocTypeLoader(), async () => {
        const defaults = cache[17] && await GraphicsDefaults.load(factory.createIndex(17));
        return SpriteLoader.loadIntoIndexedSprites(factory.createIndex(8), defaults?.mapScenes ?? 317);
    }, textureLoader);
    worldMapTiles?.dispose();
    worldMapTiles = cache?.[18] && cache[19] && cache[20] ? new WorldMapTileJob(factory, workerState, worldMapEpoch) : undefined;
    workerState.npcModelLoader = cache ? new NpcModelLoader(modelLoader, factory.getNpcTypeLoader()) : undefined;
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

    async load(operation, payload, signal) {
        let result;
        let transfer = [];
        if (operation === "default-avatar") {
            result = await workerState.playerModelLoader.buildStaticModel();
        } else if (operation === "ground-item") {
            const loader = workerState.objTypeLoader;
            const obj = await loader?.load(payload.id);
            const form = await obj?.getCountObj(loader, payload.quantity);
            const model = form && await workerState.objModelLoader.getModel(form);
            signal.throwIfAborted();
            if (model) {
                const {geometry, opaqueEnd, textureIds} = buildGroundItemGeometry(model, transparentTextures);
                const {textures, textureScrolls} = await loadMaterials(textureIds);
                const decoded = decodeActorTextures(textures, payload.textureSize);
                result = {geometry, opaqueEnd, textures: decoded, textureScrolls};
                transfer = [geometry.buffer, ...decoded.flatMap(([, levels]) => levels.map(pixels => pixels.buffer))];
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
        } else if (operation === "instance-terrain") {
            if (!workerState.sceneBuilder) throw new Error("Instance terrain requires cache-backed scene data.");
            const state = {...workerState, floorMaterials: await workerState.floorMaterialsLoader.get(0)};
            signal.throwIfAborted();
            const scene = await mapDataLoader.load(state, payload, signal);
            const squares = await instanceTerrainSquares(scene, payload.instance, signal, textureLoader, payload.locUpdate, transparentTextures, state.floorMaterials);
            if (payload.worldEntity) {
                // Keep the deck's source and geometry in one worker job. Requeuing
                // between stages lets unrelated mainland builds delay the reveal.
                const mapData = new Map(), borderScenery = new WeakMap();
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
                result = payload.locUpdate ? squares : {
                    squares, minimapMap: await runWithSparseRetry(workerState,
                        () => loadInstanceMinimapData(workerState, scene, payload), signal),
                };
            }
        } else if (operation === "terrain") {
            const {locSourceUpdate} = payload;
            let locSource, sceneryKey;
            if (locSourceUpdate) {
                locSource = await runWithSparseRetry(workerState,
                    () => loadSquareLocs(payload.scene, locSourceUpdate, signal), signal);
                const scene = applySquareLocs(payload.scene, locSource);
                const {plane, variantKey} = resolveScenery(scene, payload.level, locSourceUpdate.sceneryVars,
                    locSourceUpdate.locUpdates.locAnimationOverrides, payload.allPlanes);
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
            const { scene, level, layers, textures, textureSize, heightMapSquares, source, locUpdate } = payload;
            const instances = locUpdate ? undefined : npcInstances;
            const squareId = getMapSquareId(...scene.square);
            let key, chunks;
            try {
                if (isCacheable(payload)) {
                    key = await terrainCacheKey(payload);
                    result = await mapSquareCache.get(key, stored => { chunks = stored; });
                    if (result && !varReadsMatch(VarManager.fromSceneryVars(payload.minimapVars ?? {}), result.reads ?? [])) {
                        result = chunks = undefined;
                    }
                    if (chunks) mapDataLoader.sceneChunkCache.store(squareId, chunks);
                }
            } catch {
                // Storage is optional. Build the square normally on cache errors.
            }
            signal.throwIfAborted();
            const meshMiss = !result;
            if (meshMiss && payload.sceneLocUpdates && locUpdate !== "door" &&
                scene.planes.some(plane => plane.locations.some(([id, , , shape]) => {
                    const type = scene.types[id];
                    return type && scenerySharesNormals(type, shape);
                }))) {
                const border = await runWithSparseRetry(workerState, async () => {
                    const builder = workerState.sceneBuilder;
                    await builder.locTypeLoader.init(signal);
                    const result = await builder.buildLocBorders(scene, payload.sceneLocUpdates, workerState.modelIndex, signal);
                    await loadSquareLocModels(result, undefined, signal);
                    return result;
                }, signal);
                scene.normalBorders = [border];
            }
            result ??= await runWithSparseRetry(workerState,
                () => new BuildSteps(signal).run(mapDataLoader.buildGeometrySteps(payload, signal, transparentTextures)), signal);
            if (meshMiss) {
                result.collisionDatas = scene.collisionDatas;
                if (scene.terrainBorderRenderFlags) {
                    result.collisionDatas = await runWithSparseRetry(workerState, async () => {
                        const builder = workerState.sceneBuilder;
                        await builder.locTypeLoader.init(signal);
                        return builder.buildSquareCollision(scene, payload.sceneLocUpdates ?? {}, signal);
                    }, signal);
                }
            }
            if (key && meshMiss) {
                chunks = mapDataLoader.sceneChunkCache.geometryView(squareId, result.geometry, result.opaqueEnd);
            }
            const heightMapMiss = heightMapSquares && !result.heightMapTextureData;
            if (heightMapMiss) result.heightMapTextureData = mapDataLoader.buildHeightMapTexture(payload);
            // TSPS persists the finished square, including its animated loc groups.
            if (!payload.instance && result.animatedLocations?.length && !result.sceneryTracks) {
                result.sceneryTracks = await sceneryAnimations({...payload, locations: result.animatedLocations}, signal);
            }
            // A stored all-plane square is drawable now. The renderer requests
            // missing minimap floors separately, without blocking publication.
            const minimapImageMissing = meshMiss && !payload.instance && !locUpdate &&
                (!result.minimapBlobs?.[level] || result.minimapPalette?.[level] !== getPaletteBrightness());
            if (locUpdate !== "door" && (!payload.instance || locUpdate) &&
                (!result.minimapIcons || minimapImageMissing) && workerState.sceneBuilder) {
                Object.assign(result, await runWithSparseRetry(workerState,
                    () => loadMinimapData(workerState, payload, minimapImageMissing, signal), signal));
                signal.throwIfAborted();
            }
            if (key && (meshMiss || (source && heightMapMiss))) {
                // Exported geometry keys do not cover the height map's surface materials.
                const {heightMapTextureData, ...geometry} = result;
                try { await mapSquareCache.put(key, source ? result : geometry, chunks); } catch {}
            }
            if (!heightMapSquares) result.heightMapTextureData = new Int16Array(0);
            result.textures = await Promise.all(textures.map(async ([id, data]) => {
                const rgba = data ?? (await textureLoader.getTexture(id)).rgba;
                return [id, textureLevels(rgba, textureSize)];
            }));
            // On a restored hit the worker's fragments still reference this buffer.
            // Transferring it would detach the chunks before the first loc update.
            transfer = [!meshMiss && chunks ? undefined : result.geometry, result.terrainVertices, result.indices, result.floor, result.heightMapTextureData,
                result.doors?.geometry].filter(Boolean).map(array => array.buffer);
            for (const data of [result.nativeScenery, result.doors?.nativeScenery]) {
                if (data) transfer.push(data.vertices.buffer, data.indices.buffer, data.modelTextureData.buffer);
            }
            transfer.push(
                ...[result.tileRenderFlags, result.bridgeSurfaceFlags, result.tilePresenceByLevel,
                    result.tileLocOffsetsByLevel, result.tileLocIdsByLevel, result.tileLocTypeRotByLevel, result.objSurfaceHeights,
                    result.roofLocPlanes, result.roofTerrainPlanes, result.doors?.roofLocPlanes,
                    result.terrainPickTileOffsets, result.terrainPickTriangles, result.terrainPickVertices, result.terrainPickPlanes]
                    .flat().filter(Boolean).map(array => array.buffer),
                ...result.textures.flatMap(([, levels]) => levels.map(pixels => pixels.buffer)));
            // Instance source arrays can be reused for subsequent partial map refreshes.
            if (!payload.instance) transfer.push(...(result.collisionDatas ?? []).map(map => map.flags.buffer));
            transfer.push(...new Set(result.sceneryTracks?.flatMap(track => track.geometry
                ? [track.geometry.vertices.buffer, track.geometry.indices.buffer] : [])));
            if (locSource) Object.assign(result, {locSource, sceneryKey});
            result.npcModels = new Map();
            const squareTypes = instances && new Set(
                squareNpcInstances(instances, ...scene.square, level).map(instance => instance.type));
            const types = payload.npcTypes ?? squareTypes ?? [];

            for (const type of types) {
                signal.throwIfAborted();
                if (squareTypes && !squareTypes.has(type)) {
                    result.npcModels.set(type, {skipped: true});
                    continue;
                }
                try {
                    const model = await runWithSparseRetry(workerState, () =>
                        buildNpcStaticModel(type, undefined, textureSize, layers, transfer, signal), signal);
                    result.npcModels.set(type, model);
                } catch (error) {
                    result.npcModels.set(type, { error: error.message });
                }
            }
        } else if (operation === "scenery-animations") {
            result = await sceneryAnimations(payload, signal);
            transfer = [...new Set(result.flatMap(track => [track.geometry.vertices.buffer, track.geometry.indices.buffer]))];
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
            const changedLocs = updates?.extraLocs?.length || updates?.locOverrides?.length;
            const key = !changedLocs && workerState.sceneBuilder && cacheKey(payload);

            try {
                if (key) {
                    try { result = await mapSquareCache.get(key); } catch {}
                    signal.throwIfAborted();
                    if (result) {
                        result.sourceCacheKey = key;
                        return {result, transfer};
                    }
                }
                if (payload.square) {
                    result = await mapDataLoader.load(workerState, {mapX: payload.square[0], mapY: payload.square[1]}, signal);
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
                            await builder.buildSquareShadows(result, signal);
                            delete result.workerShadows;
                        }
                        delete result.workerLocs;
                    }
                    if (result.modelIds) await loadSquareLocModels(result, selections, signal);
                    if (result.sourceTextureIds) {
                        const ids = result.sourceTextureIds;
                        Object.assign(result, payload.embedTextures ? await loadMaterials(ids) : await textureLoader.squareMaterials(ids));
                        delete result.sourceTextureIds;
                    }
                }
                if (key && result && !signal.aborted) {
                    result.sourceCacheKey = key;
                    try { await mapSquareCache.put(key, result); } catch {}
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
        self.postMessage({id, result: reply?.result}, reply?.transfer ?? []);
    } catch (error) {
        self.postMessage({id, error: error.message});
    } finally {
        if (operation === "load") mapBuilds.delete(id);
    }
};
