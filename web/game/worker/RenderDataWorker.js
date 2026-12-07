import { Dat2CacheLoaderFactory } from "../../rs/cache/loader/Dat2CacheLoaderFactory.js";
import { LocModelLoader } from "../../rs/config/loctype/LocModelLoader.js";
import { loadFloorMaterials } from "../../rs/config/floortype/FloorTypeLoader.js";
import { SceneBuilder } from "../../rs/scene/SceneBuilder.js";
import { runWithSparseRetry } from "./SparseRetry.js";
import { NpcPoseJob } from "./NpcPoseJob.js";
import { GroupCache } from "../../rs/cache/CacheIndex.js";
import { renderMesh } from "../../rs/model/ModelData.js";
import { ArchiveSeqTypeLoader } from "../../rs/config/seqtype/SeqTypeLoader.js";
import { ArchiveNpcTypeLoader } from "../../rs/config/npctype/NpcTypeLoader.js";
import { PlayerModelLoader } from "../../rs/config/player/PlayerModelLoader.js";
import { NpcModelLoader } from "../../rs/config/npctype/NpcModelLoader.js";
import { DynamicNpcAnimLoader } from "../../render/npc/DynamicNpcAnimLoader.js";
import { SceneBuffer, buildNpcGeometry, indexTerrain } from "../../render/buffer/SceneBuffer.js";
import { SCENE_BORDER_SIZE, loadOrdinaryLocTrack, SdMapDataLoader, instanceTerrainSquares, squareNpcInstances, loadHeightMapTextureData } from "../../render/loader/SdMapDataLoader.js";
import { makeGeometry, sceneryOrientations, squareHeight } from "../../scene_geometry.js";
import { createTerrainCache, terrainCacheKey } from "../../terrain_cache.js";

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

function decodePose(pose, encoding) {
    if (encoding === undefined) return pose;
    if (encoding !== "f32le") throw new Error("Unsupported skeletal pose encoding.");
    return pose.map(values => {
        const data = Uint8Array.from(atob(values), character => character.charCodeAt(0));
        if (data.byteLength % 4) throw new Error("Invalid skeletal pose data.");
        const view = new DataView(data.buffer);
        return Float32Array.from({ length: data.byteLength / 4 }, (_, index) => view.getFloat32(index * 4, true));
    });
}

let npcAnimLoader = new DynamicNpcAnimLoader();

let npcModelLoader, squareModels;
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
    if (npcModelLoader) {
        const model = await npcModelLoader.getModel(type);
        if (!model) return;
        const ids = withTextures ? new Set(Object.values(model.meshes[0].materials).map(material => material[0])) : [];
        return { ...model, ...await loadMaterials(ids) };
    }
    const response = await fetch(`/scene/npc/${type}.json`);
    if (response.status === 404) return;
    if (!response.ok) throw new Error("NPC assets are unavailable.");
    return response.json();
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

function readSceneryTrack(id, shape, variantId, orientation, type, native) {
    const modelShape = shape === 11 ? 10 : shape >= 5 && shape <= 8 ? 4 : shape;
    const [scaleX, , scaleZ] = type.resize;
    const [offsetX, , offsetZ] = type.offset;
    const basis = offsetX || offsetZ ? orientation : orientation & (scaleX === scaleZ ? 4 : 5);
    const path = variantId === undefined ? `${id}/${modelShape}` : `${id}/${modelShape}/${variantId}`;
    const key = native ? `native/${path}/${orientation}/${native.seqId}` : `${path}/animations.json${basis ? `?orientation=${basis}` : ""}`;
    if (sceneryTracks.has(key)) return sceneryTracks.get(key);
    const request = (native ? loadOrdinaryLocTrack(workerState.sceneBuilder, variantId ?? id, modelShape,
        orientation, native.seqId, native.seqRandomStart) : fetch(`/scene/loc/${key}`).then(response => {
        if (response.status === 404) return null;
        if (!response.ok) throw new Error("Scenery animation is unavailable.");
        return response.json();
    })).catch(error => {
        if (sceneryTracks.get(key) === request) sceneryTracks.delete(key);
        throw error;
    });
    sceneryTracks.set(key, request);
    if (sceneryTracks.size > 16) sceneryTracks.delete(sceneryTracks.keys().next().value);
    return request;
}

function scrollingGeometryBounds(geometry, scrollingLayers) {
    if (!scrollingLayers?.size) return null;
    const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
    for (let i = 0; i < geometry.length; i += 9) {
        if (!scrollingLayers.has(Math.floor(geometry[i + 8]))) continue;
        for (let axis = 0; axis < 3; axis++) {
            min[axis] = Math.min(min[axis], geometry[i + axis]);
            max[axis] = Math.max(max[axis], geometry[i + axis]);
        }
    }
    return min[0] === Infinity ? null : { min, max };
}

async function sceneryAnimations({ scene, level, layers, heights, locations, scrollingLayers }) {
    const [x, z] = scene.square.map(value => value * 64);
    const height = (u, v, mapLevel = level) => squareHeight(heights, mapLevel, x + u, z + v, scene);
    const tracks = [];
    const groups = new Map();
    const locTypes = workerState.sceneBuilder?.locTypeLoader;
    if (locTypes) await locTypes.init();
    const flat = () => 0;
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
        const { index } = range;
        const [id, tileX, tileZ, shape, angle, models, baseId = id, mapLevel = level] = scene.planes[level].locations[index];
        const type = scene.types[id];
        const ownSequence = type.seqId;
        const orientations = sceneryOrientations(shape, angle);
        const source = ownSequence != null ? type : scene.types[baseId];
        const key = [baseId, tileX, tileZ, shape, angle, mapLevel, source.seqId].join(",");
        const parent = scene.types[baseId] ?? type;
        const vertexGround = locTypes ? locTypes.load(baseId)?.contourGroundType > 0 :
            Boolean(parent.contourGround || parent.contourLimit);
        const groundPlane = vertexGround ? mapLevel : undefined;
        const buildHeight = vertexGround ? flat : height;
        const groupKey = [id, shape, angle, source.seqId, vertexGround, ...models].join(",");
        const group = groups.get(groupKey);
        if (group) {
            const rest = makeGeometry(scene, level, layers, buildHeight, index, null, transparentTextures, vertexGround);
            const offset = rest.bounds.min.map((value, axis) => value - group.origin[axis]);
            const bounds = placedBounds(group.bounds, offset, groundPlane);
            tracks.push({...group.track, ...range, bounds, offset, groundPlane, key, randomStart: source.seqRandomStart});
            continue;
        }
        const native = workerState.sceneBuilder ? source : undefined;
        const requestTrack = orientation => (ownSequence != null
            ? readSceneryTrack(id, shape, undefined, orientation, type, native)
            : readSceneryTrack(baseId, shape, id, orientation, type, native)).catch(() => null);
        const track = await requestTrack(orientations[0]);
        if (!track || track.seqId !== (ownSequence ?? scene.types[baseId].seqId)) continue;
        const { durations, loopStart, looping, seqRandomStart } = track;
        const { poseIndices = durations.map((_, frame) => frame) } = track;
        if (!durations.length || poseIndices.length !== durations.length ||
            poseIndices.some(pose => !Number.isInteger(pose) || pose < 0 || pose >= track.poses.length) ||
            durations.some(duration => !Number.isFinite(duration) || duration <= 0) ||
            !Number.isInteger(loopStart) || loopStart < 0 || loopStart >= durations.length) continue;

        const oriented = track.poseSpace === "oriented";
        const prepared = oriented || track.poseSpace === "scenery-bind";
        const orientationTracks = await Promise.all(orientations.map((orientation, i) =>
            prepared && i > 0 ? requestTrack(orientation) : track));
        if (orientationTracks.some(other => !other || other.seqId !== track.seqId ||
            other.poseSpace !== track.poseSpace || other.poses.length !== track.poses.length ||
            models.length !== other.modelIds.length || models.some((model, i) => model !== other.modelIds[i]))) continue;
        const poseBuffers = new Map();
        const decoded = orientationTracks.map(other => {
            if (!poseBuffers.has(other)) poseBuffers.set(other, other.poses.map(pose => decodePose(pose, other.poseEncoding)));
            return poseBuffers.get(other);
        });
        if (decoded.some(poses => poses.some(pose => pose.length !== models.length ||
            pose.some((vertices, i) => vertices.length !== scene.models[models[i]].vertices.length)))) continue;

        const rest = makeGeometry(scene, level, layers, buildHeight, index, null, transparentTextures, vertexGround);
        const frames = track.poses.map((_, poseIndex) => {
            const poses = new Map(orientations.map((orientation, i) => [orientation, {
                prepared, oriented, vertices: decoded[i][poseIndex], faceColors: orientationTracks[i].faceColors?.[poseIndex],
                faceOpacities: orientationTracks[i].faceOpacities?.[poseIndex],
            }]));
            return makeGeometry(scene, level, layers, buildHeight, index, poses, transparentTextures, vertexGround);
        });
        // Every pose, including the static fallback, must remain visible at the frustum edge.
        const origin = rest.bounds.min.slice();
        const bounds = rest.bounds;
        for (const frame of frames) {
            for (let axis = 0; axis < 3; axis++) {
                bounds.min[axis] = Math.min(bounds.min[axis], frame.bounds.min[axis]);
                bounds.max[axis] = Math.max(bounds.max[axis], frame.bounds.max[axis]);
            }
        }
        tracks.push({ ...range, durations, loopStart, looping, poseIndices, randomStart: seqRandomStart, groundPlane,
            bounds: placedBounds(bounds, [0, 0, 0], groundPlane),
            geometry: SceneBuffer.indexAnimationFrames([...frames, rest]),
            usesScrollingTexture: scrollingGeometryBounds(rest.geometry, scrollingLayers) !== null,
            key, offset: [0, 0, 0],
        });
        groups.set(groupKey, {origin, bounds, track: tracks.at(-1)});
    }
    return tracks;
}

const mapBuilds = new Map();

const terrainCache = createTerrainCache();

let npcInstances;
const mapDataLoader = new SdMapDataLoader();
const workerState = {actors, readNpcModel, scenePasses: 0,
    get npcAnimLoader() { return npcAnimLoader; }};
let npcPoses = new NpcPoseJob(workerState);

function initWorker(cache, instances, textureIds, configGroups) {
    transparentTextures = new Set(textureIds);
    workerState.transparentTextures = transparentTextures;
    for (const build of mapBuilds.values()) build.abort();
    actors.clear();
    npcPoses.dispose();
    npcPoses = new NpcPoseJob(workerState);
    sceneryTracks.clear();
    npcInstances = instances;
    workerState.modelIndex = cache?.[7];
    const factory = cache && new Dat2CacheLoaderFactory(cache, configGroups);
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
    const seqTypeLoader = configIndex && ArchiveSeqTypeLoader.fromIndex(configIndex);
    workerState.sceneBuilder = cache?.[5] && new SceneBuilder(factory.getMapFileLoader(), factory.getLocTypeLoader(), new LocModelLoader(modelLoader, { ...animationLoaders, seqTypeLoader }));
    npcAnimLoader = new DynamicNpcAnimLoader(animationLoaders, transparentTextures);
    workerState.textureIds = cache?.[9]?.[0];
    workerState.playerModelLoader = cache && new PlayerModelLoader(factory.getIdkTypeLoader(), modelLoader, factory.getObjTypeLoader());
    textureLoader = factory?.getTextureLoader();
    npcModelLoader = cache ? new NpcModelLoader(modelLoader, new ArchiveNpcTypeLoader(configIndex)) : undefined;
}

const worker = {
    cancelLoad(id) { mapBuilds.get(id)?.abort(); },
    initCache(cache, instances, textureIds, configGroups) { initWorker(cache, instances, textureIds, configGroups); },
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
        } else if (operation === "instance-terrain") {
            if (!workerState.sceneBuilder) throw new Error("Instance terrain requires cache 2777.");
            const state = {...workerState, floorMaterials: await workerState.floorMaterialsLoader.get(0)};
            signal.throwIfAborted();
            const scene = await mapDataLoader.load(state, payload, signal);
            result = await instanceTerrainSquares(scene, payload.instance, signal, textureLoader);
        } else if (operation === "terrain") {
            const { scene, level, layers, heights, textures, textureSize, scrollingLayers } = payload;
            const instances = npcInstances;
            const [x, z] = scene.square.map(value => value * 64);
            let key;
            try {
                key = await terrainCacheKey(payload);
                result = await terrainCache.get(key);
            } catch {
                // Storage is optional. Build the square normally on cache errors.
            }
            signal.throwIfAborted();
            if (!result) {
                result = await runWithSparseRetry(workerState, () => makeGeometry(scene, level, layers,
                    (u, v, mapLevel = level) => squareHeight(heights, mapLevel, x + u, z + v, scene)), signal);
                result.scrollBounds = scrollingGeometryBounds(result.geometry, scrollingLayers);
                indexTerrain(result);
                if (key) {
                    try { await terrainCache.put(key, result); } catch {}
                }
            }
            const { heightMapSquares } = payload;
            result.heightMapTextureData = heightMapSquares
                ? loadHeightMapTextureData(scene, heightMapSquares,
                    (plane, x, z) => squareHeight(heights, plane, x, z, scene))
                : new Int16Array(0);
            result.textures = await Promise.all(textures.map(async ([id, data]) => {
                const rgba = data ?? (await textureLoader.getTexture(id)).rgba;
                return [id, textureLevels(rgba, textureSize)];
            }));
            transfer = [result.geometry.buffer, result.terrainVertices.buffer, result.indices.buffer, result.floor.buffer, result.heightMapTextureData.buffer,
                ...result.textures.flatMap(([, levels]) => levels.map(pixels => pixels.buffer))];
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
            result = await sceneryAnimations(payload);
            transfer = [...new Set(result.flatMap(track => [track.geometry.vertices.buffer, track.geometry.indices.buffer]))];
        } else if (operation === "worn-player" || operation === "npc-model") {
            const { equipment, textureSize } = payload;

            let model;
            try {
                const npcType = operation === "npc-model" ? payload.type : equipment.match(/^npc-(\d+)$/)?.[1];
                if (npcModelLoader && npcType !== undefined) {
                    model = await readNpcModel(npcType);
                    if (!model) return;
                } else if (workerState.playerModelLoader) {
                    const mesh = await workerState.playerModelLoader.buildStaticModelFromEquipment(equipment);
                    signal.throwIfAborted();
                    const ids = new Set(Object.values(mesh.materials).map(material => material[0]));
                    model = {meshes: [mesh], ...await loadMaterials(ids)};
                } else {
                    const url = operation === "npc-model" ? `/scene/npc/${payload.type}/model.json` : `/scene/player/${equipment}.json`;
                    const response = await fetch(url, {signal});
                    if (response.status === 404) return;
                    if (!response.ok) throw new Error("Actor model is unavailable.");
                    model = await response.json();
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

            try {
                if (payload.square) {
                    result = await mapDataLoader.load(workerState, {mapX: payload.square[0], mapY: payload.square[1]}, signal);
                } else {
                    const response = await fetch(url, {signal});
                    if (response.ok) result = await response.json();
                    else if (required || response.status !== 404) throw new Error("Scene assets are unavailable.");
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
                        selections = builder.decodeLocs(result, data, workerState.modelIndex);
                        if (result.workerShadows) {
                            await builder.buildSquareShadows(result, signal);
                            delete result.workerShadows;
                        }
                        delete result.workerLocs;
                    }
                    if (result.modelIds) {
                        const ids = result.modelIds;
                        result.models = {};
                        // Bound simultaneous DAT2 requests and stop issuing them on window cancellation.
                        const models = squareModels;
                        let next = 0;
                        const loadModels = async () => {
                            while (next < ids.length) {
                                signal.throwIfAborted();
                                const id = ids[next++];
                                try {
                                    result.models[id] = await models.get(id);
                                } catch (error) {
                                    next = ids.length;
                                    throw error;
                                }
                            }
                        };
                        await Promise.all(Array.from({length: Math.min(ids.length, 8)}, loadModels));
                        delete result.modelIds;
                    }
                    if (selections) {
                        const textures = new Set(result.sourceTextureIds);
                        const meshTextures = new Map();
                        for (const {models, retexture} of selections.values()) {
                            for (const id of models) {
                                if (!meshTextures.has(id)) {
                                    meshTextures.set(id, new Set(Object.values(result.models[id].materials).map(face => face[0])));
                                }
                                for (const texture of meshTextures.get(id)) textures.add(retexture[texture] ?? texture);
                            }
                        }
                        result.sourceTextureIds = result.textureIds.filter(id => textures.has(id));
                    }
                    if (result.sourceTextureIds) {
                        Object.assign(result, await textureLoader.squareMaterials(result.sourceTextureIds));
                        delete result.sourceTextureIds;
                    }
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

self.onmessage = async ({data: {id, operation, payload}}) => {
    if (operation === "cancelLoad") return worker.cancelLoad(id);
    try {
        let reply;
        switch (operation) {
            case "initCache": worker.initCache(payload.cache, payload.npcInstances, payload.transparentTextureIds, payload.configGroups); break;
            case "setNpcInstances": worker.setNpcInstances(payload); break;
            case "loadNpcPose": reply = await worker.loadNpcPose(payload); break;
            case "load": {
                const controller = new AbortController();
                mapBuilds.set(id, controller);
                reply = await worker.load(payload.loader, payload.input, controller.signal);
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
