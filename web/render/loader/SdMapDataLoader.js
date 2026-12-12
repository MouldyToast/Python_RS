import { simplifyFarModel } from "./FarScene.js";
import gameCache from "../../game-cache.json" with { type: "json" };
import {loadMinimapBlob} from "../../game/worker/MinimapData.js";
import { collectObjSurfaceHeights, createObjSurfaceHeights, isObjSurface, setObjSurfaceHeight } from "../../rs/scene/ObjSurfaceHeights.js";
import { VarManager } from "../../rs/config/vartype/VarManager.js";
import { EXCLUDED_SEQUENCES } from "../../game/plugins/animationsmoothing/exclusions.js";
import { ModelHashBuffer, getMeshSignature, getModelSignature } from "../buffer/ModelHashBuffer.js";
import { SceneChunkCache } from "./SceneChunkCache.js";
import { SceneBuffer, indexTerrain } from "../buffer/SceneBuffer.js";
import { finishBuild } from "../../common/utils/BuildSteps.js";
import { makeGeometry, makeGeometrySteps, squareHeight } from "../../scene_geometry.js";
import { NULL_DRAW_RANGE } from "../DrawRange.js";
import { isRoofLocModelType, isDoorLocType } from "../loc/SceneLocs.js";
import { LocEntity } from "../../rs/scene/entity/LocEntity.js";
import { preparedLocSequence } from "../../rs/scene/LocPacketAnimation.js";
import { getMapSquareId } from "../../rs/map/MapFileIndex.js";
import { npcOwnerMapId } from "../npc/NpcRenderTemplate.js";
import { TILE_FACES } from "../../rs/scene/SceneTileModel.js";
import {
    HEIGHT_MAP_LAYERS, MAX_LEVELS, TILE_SURFACE_NONE, TILE_SURFACE_PLAIN, TILE_SURFACE_SHAPED,
} from "../../game/scene/TileSurface.js";

import { TILE_FLAG_BRIDGE } from "../../game/scene/TileRenderFlags.js";

const MAP_SQUARE_SIZE = 64;
const UNITS_TILE_HEIGHT_BASIS = 8;

function extractMinimapIcons(plane, locTypes, elements, values) {
    const vars = VarManager.fromSceneryVars(values ?? {});
    const icons = new Map();
    for (const [id, localX, localY, type] of plane?.minimapLocs ?? plane?.locPlacements ?? []) {
        if (type !== 22) continue;
        let loc = locTypes.load(id);
        if (loc?.transforms) loc = loc.transform(vars, locTypes);
        if (!(loc?.mapFunctionId >= 0)) continue;
        const element = elements.load(loc.mapFunctionId);
        if (element?.minimapVisible && element.spriteId >= 0) {
            const key = `${localX},${localY}`;
            if (!icons.has(key)) icons.set(key, {localX, localY, spriteId: element.spriteId});
        }
    }
    return [...icons.values()];
}

export async function loadMinimapData(state, {scene, neighbors, level, instance, minimapVars, locUpdate}, imageMissing) {
    const locTypes = state.sceneBuilder.locTypeLoader;
    await Promise.all([locTypes.init(), state.mapElementTypeLoader.init()]);
    const minimapIcons = scene.planes.map(plane => extractMinimapIcons(plane, locTypes, state.mapElementTypeLoader, minimapVars));
    const result = {minimapIcons};
    if (imageMissing && !locUpdate) {
        result.minimapBlobs = [];
        for (const plane of instance ? [0, 1, 2, 3] : [level]) {
            result.minimapBlobs[plane] = await loadMinimapBlob(state.minimapImageRenderer, scene, plane, neighbors);
        }
    }
    return result;
}

export async function loadInstanceMinimapData(state, scene, input) {
    const size = scene.sizeX;
    const planes = scene.tileModels.map(({tiles, blended}, level) => {
        const plane = {colors: [], overlays: {}, underlayCorners: [], renderFlags: {}, locPlacements: []};
        for (const [index, model] of tiles) {
            const x = Math.floor(index / size), y = index % size;
            if (model.underlay) {
                plane.colors[index] = model.underlay[0];
                plane.underlayCorners[x * (size + 1) + y] = blended[x][y];
            }
            if (model.overlay) plane.overlays[index] = [...model.overlay, model.shape, model.rotation, model.secondary];
        }
        for (let x = 0; x < size; x++) {
            for (let y = 0; y < size; y++) {
                const flags = scene.tileRenderFlags[level][x][y];
                if (flags) plane.renderFlags[x * size + y] = flags;
            }
        }
        return plane;
    });
    for (const {id, x, y, level, type, rotation} of scene.locations) {
        planes[level].locPlacements.push([id, x, y, type, rotation]);
    }
    const {regionX, regionY} = input.instance;
    return {size, x: (regionX - 6) * 8, z: (regionY - 6) * 8,
        ...await loadMinimapData(state, {scene: {size, planes}, instance: true, minimapVars: input.sceneryVars}, true)};
}

export const SCENE_BORDER_SIZE = 6;
export const HEIGHT_MAP_SIZE = MAP_SQUARE_SIZE + SCENE_BORDER_SIZE * 2;

function tileSurfaceKind(square, level, tile) {
    // Scene.applyBridgeLinks shifts tile models down but leaves tileHeights alone.
    const bridge = square.planes[1].renderFlags?.[tile] & 2;
    const plane = square.planes[level + Number(Boolean(bridge))];
    if (!plane) return TILE_SURFACE_NONE;

    const [overlayColor, overlayTexture, shape, rotation] = plane.overlays[tile] ?? [null, null, -1, 0];
    const hasUnderlay = plane.colors[tile] != null || plane.floorTextures[tile] != null;
    const hasOverlay = overlayColor != null || overlayTexture != null;
    const modelShape = shape + 1;
    const hasFaces = TILE_FACES[modelShape][rotation].some(face => face.overlay ? hasOverlay : hasUnderlay);
    if (!hasFaces) return TILE_SURFACE_NONE;
    return modelShape <= 2 ? TILE_SURFACE_PLAIN : TILE_SURFACE_SHAPED;
}

export function loadHeightMapTextureData(scene, squares, height) {
    const baseX = scene.square[0] * MAP_SQUARE_SIZE - SCENE_BORDER_SIZE;
    const baseZ = scene.square[1] * MAP_SQUARE_SIZE - SCENE_BORDER_SIZE;
    const layerSize = HEIGHT_MAP_SIZE * HEIGHT_MAP_SIZE;
    const data = new Int16Array(HEIGHT_MAP_LAYERS * layerSize);
    for (let iz = 0; iz < HEIGHT_MAP_SIZE; iz++) {
        const z = baseZ + iz;
        for (let ix = 0; ix < HEIGHT_MAP_SIZE; ix++) {
            const x = baseX + ix;
            const square = squares.get(`${x >> 6},${z >> 6}`);
            const tile = (x & 63) * MAP_SQUARE_SIZE + (z & 63);
            const index = iz * HEIGHT_MAP_SIZE + ix;
            for (let level = 0; level < MAX_LEVELS; level++) {
                data[level * layerSize + index] = Math.trunc(height(level, x, z) * 128 / UNITS_TILE_HEIGHT_BASIS);
                if (square) {
                    data[(MAX_LEVELS + level) * layerSize + index] = tileSurfaceKind(square, level, tile);
                }
            }
        }
    }
    return data;
}

export function squareNpcInstances(all, mapX, mapY, maxLevel) {
    const maxPlane = Math.max(0, maxLevel | 0);
    const mapId = getMapSquareId(mapX, mapY);
    return all.filter(instance => {
        if (instance.level > maxPlane) return false;
        if (typeof instance.worldViewId === "number" && instance.worldViewId >= 0) {
            const overlay = 200 + (instance.worldViewId | 0);
            return getMapSquareId(overlay, overlay) === mapId;
        }
        return npcOwnerMapId(instance) === mapId;
    });
}

export function createNpcRenderBundles(instances, models) {
    const grouped = new Map();
    for (const instance of instances) {
        let bundle = grouped.get(instance.type);
        if (!bundle) {
            bundle = { template: models.get(instance.type), instances: [] };
            grouped.set(instance.type, bundle);
        }
        bundle.instances.push(instance);
    }
    return Array.from(grouped.values());
}

function defaultLocSequence(type) {
    return type.seqId !== -1 ? type.seqId : type.randomSeqIds?.[0] ?? -1;
}

// The ordinary-square buffer still indexes each source mesh separately.
export async function loadOrdinaryLocTrack(builder, id, shape, orientation, seqId, seqRandomStart) {
    await builder.locTypeLoader.init();
    const type = builder.locTypeLoader.load(id);
    const modelIds = type?.models?.[shape];
    if (!modelIds?.length) return;
    const loader = builder.locModelLoader;
    const sequence = await loader.seqTypeLoader.get(seqId);
    if (!sequence) return;
    const skeletal = sequence.skeletalId >= 0;
    const count = skeletal ? sequence.skeletalDuration : sequence.frameIds?.length;
    if (!count) return;
    const durations = [], poses = [], poseIndices = [], faceOpacities = [], faceColors = [];
    const unique = new Map();
    let faceUvs;
    for (let frame = 0; frame < count; frame++) {
        durations.push(20 * (skeletal ? 1 : Math.max(1, sequence.frameLengths[frame])));
        const key = skeletal ? frame : sequence.frameIds[frame];
        if (!unique.has(key)) {
            const model = await loader.getModelAnimated(type, shape, orientation, seqId, frame);
            if (!model) return;
            const parts = model.sourceParts ?? [{faceCount: model.faceCount}];
            const pose = [], alphas = [], colors = [];
            if (!faceUvs) {
                let start = 0;
                faceUvs = parts.map(({faceCount}) => {
                    const end = start + faceCount * 6;
                    const uvs = model.uvs?.subarray(start, end);
                    start = end;
                    return uvs;
                });
            }
            let face = 0;
            for (const part of parts) {
                const count = part.vertices?.length ?? model.verticesCount;
                const vertices = new Float32Array(count * 3);
                for (let i = 0; i < count; i++) {
                    const vertex = part.vertices?.[i] ?? i;
                    if (vertex < 0) continue; // No face or texture references this source vertex.
                    vertices[i * 3] = model.verticesX[vertex];
                    vertices[i * 3 + 1] = model.verticesY[vertex];
                    vertices[i * 3 + 2] = model.verticesZ[vertex];
                }
                pose.push(vertices);
                const end = face + part.faceCount;
                colors.push(model.faceColors.subarray(face, end));
                alphas.push(model.faceAlphas && Uint8Array.from(model.faceAlphas.subarray(face, end),
                    alpha => Math.min(255, 256 - (alpha === -1 ? 253 : alpha & 255))));
                face = end;
            }
            unique.set(key, poses.length);
            poses.push(pose);
            faceOpacities.push(alphas);
            faceColors.push(colors);
        }
        poseIndices.push(unique.get(key));
    }
    const looping = sequence.frameStep > 0 && sequence.frameStep <= count;
    return {seqId, seqRandomStart, modelIds, durations, poses, poseIndices, faceOpacities, faceColors, faceUvs, skeletal,
        looping, loopStart: looping ? count - sequence.frameStep : 0};
}

async function addLocAnimationFrames(sceneBuf, loader, entity, type, signal, smooth) {
    const sequence = await loader.seqTypeLoader.get(entity.seqId);
    if (!sequence) return;
    const skeletal = sequence.skeletalId >= 0;
    const count = skeletal ? sequence.skeletalDuration : sequence.frameIds?.length;
    if (!count) return;
    const frames = [], framesAlpha = [];
    const doubleSided = isRoofLocModelType(entity.type);
    function append(model) {
        frames.push(model ? sceneBuf.addModelAnimFrame(model, false, undefined, doubleSided) : NULL_DRAW_RANGE);
        framesAlpha.push(model ? sceneBuf.addModelAnimFrame(model, true, undefined, doubleSided) : NULL_DRAW_RANGE);
    }
    const lengths = [], starts = [], sourceFrames = [];
    let deadline = performance.now() + 8;
    for (let frame = 0; frame < count; frame++) {
        signal?.throwIfAborted();
        starts.push(frames.length);
        const length = Math.max(1, sequence.frameLengths?.[frame] ?? 1);
        const next = frame + 1 < count ? frame + 1 : count - sequence.frameStep;
        const steps = smooth && (sequence.skeletalId ?? -1) < 0 && next >= 0 && next < count &&
            !EXCLUDED_SEQUENCES.has(entity.seqId) ? Math.min(length, 4) : 1;
        for (let step = 0; step < steps; step++) {
            const cycle = Math.round(step * length / steps);
            sourceFrames.push(frame);
            lengths.push(Math.round((step + 1) * length / steps) - cycle);
            append(await loader.getModelAnimated(type, entity.type, entity.rotation, entity.seqId, frame,
                undefined, cycle / length, next));
        }
        if (performance.now() >= deadline) {
            await new Promise(resolve => setTimeout(resolve, 0));
            deadline = performance.now() + 8;
        }
    }
    let baseFrame;
    if (sequence.frameStep <= 0 || preparedLocSequence(entity.id, entity.type) === entity.seqId) {
        const rest = await loader.getModelAnimated(type, entity.type, entity.rotation, -1, 0);
        if (rest) {
            baseFrame = frames.length;
            append(rest);
        }
    }
    return { frames, framesAlpha: framesAlpha.some(range => range[1]) ? framesAlpha : undefined, baseFrame, skeletal, sourceFrames, frameLengths: lengths, frameStep: sequence.frameStep > 0 && sequence.frameStep <= count ? lengths.length - starts[count - sequence.frameStep] : -1 };
}

export async function addLocEntities(scene, builder, vars = {}, signal, transparentTextures = new Set(), smooth = false, {locUpdate, residentAnimations} = {}) {
    const loader = builder.locTypeLoader;
    const varManager = VarManager.fromSceneryVars(vars);
    scene.sceneModels = [];
    scene.doorSceneModels = [];
    const sceneBuf = new SceneBuffer(transparentTextures);
    const resolved = [];
    const groups = new Map();
    scene.residentLocAnimations = [];
    for (const placement of scene.locations) {
        for (const entity of placement.models) {
            if (!(entity instanceof LocEntity)) continue;
            signal?.throwIfAborted();
            const parent = loader.load(entity.id);
            let type = parent;
            let animatedEntity = entity;
            if (parent.transforms) {
                type = parent.transform(varManager, loader);
                if (!type) continue;
                const source = defaultLocSequence(type) !== -1 ? type : parent;
                animatedEntity = new LocEntity(entity.id, entity.type, entity.rotation, entity.level,
                    entity.tileX, entity.tileY, entity.seqOverride ?? defaultLocSequence(source),
                    entity.seqRandomStartOverride ?? source.seqRandomStart,
                    entity.seqOverride, entity.seqRandomStartOverride);
            }
            const prepared = animatedEntity.seqId === -1 && entity.seqOverride === undefined
                ? preparedLocSequence(entity.id, entity.type) : undefined;
            if (prepared !== undefined) {
                animatedEntity = new LocEntity(entity.id, entity.type, entity.rotation, entity.level,
                    entity.tileX, entity.tileY, prepared, false);
            }
            const isDoor = animatedEntity.seqId === -1 && isDoorLocType(type);
            if ((locUpdate === "door" && !isDoor) || (locUpdate === "loc" && isDoor)) continue;
            if ((isDoor || animatedEntity.seqId === -1) && type.models?.[entity.type]?.length) {
                const swap = entity.rotation === 1 || entity.rotation === 3;
                const width = swap ? parent.sizeY : parent.sizeX;
                const length = swap ? parent.sizeX : parent.sizeY;
                const heights = scene.tileHeights[entity.level];
                const x = entity.tileX, y = entity.tileY;
                const left = width + x <= scene.sizeX ? x + (width >> 1) : x;
                const right = width + x <= scene.sizeX ? x + ((width + 1) >> 1) : x + 1;
                const bottom = length + y <= scene.sizeY ? y + (length >> 1) : y;
                const top = length + y <= scene.sizeY ? y + ((length + 1) >> 1) : y + 1;
                const sceneHeight = (heights[left][bottom] + heights[right][bottom] +
                    heights[left][top] + heights[right][top]) >> 2;
                const model = await builder.locModelLoader.getModelAnimated(type, entity.type, entity.rotation,
                    -1, -1, {heightMap: heights, heightMapAbove: scene.tileHeights[entity.level + 1],
                        entityX: (x << 7) + (width << 6), entityY: sceneHeight, entityZ: (y << 7) + (length << 6)});
                if (model) {
                    const target = isDoor ? scene.doorSceneModels : scene.sceneModels;
                    target.push({entity, placement, model, interactId: type.id, sceneHeight,
                        groundConforming: type.contourGroundType > 0, forceMerge: type.contourGroundType > 1});
                }
            }
            const loc = {placement, entity: animatedEntity, interactId: type.id, preparedOrigin: prepared === undefined
                ? undefined : {tileX: entity.tileX, tileY: entity.tileY, shape: entity.type}};
            resolved.push(loc);
            if (!isDoor && animatedEntity.seqId !== -1 && type.models?.[entity.type]?.length) {
                const key = [type.id, entity.type, entity.rotation, animatedEntity.seqId].join(",");
                loc.geometryKey = [placement.x, placement.y, placement.level, entity.id, key].join(",");
                if (residentAnimations?.has(loc.geometryKey)) {
                    scene.residentLocAnimations.push(loc);
                    continue;
                }
                let group = groups.get(key);
                if (!group) {
                    const anim = await addLocAnimationFrames(sceneBuf, builder.locModelLoader, animatedEntity, type, signal, smooth);
                    if (!anim) continue;
                    group = {anim, locs: []};
                    groups.set(key, group);
                }
                group.locs.push(loc);
            }
        }
    }
    scene.locAnimationGeometry = {indices: Uint32Array.from(sceneBuf.indices), models: sceneBuf.models};
    scene.locAnimatedGroups = [...groups.values()];
    return resolved;
}

export function scrollingGeometryBounds(geometry, scrollingLayers) {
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

// The square adapter stores source planes. Read the same tile slots that
// Scene.setLinkBelow exposes in TSPS before flattening the locs at their origins.
export function buildTileLocData(scene) {
    const span = MAP_SQUARE_SIZE;
    const tileCount = span * span;
    const tileRenderFlags = scene.planes.map(plane => {
        const flags = new Uint8Array(tileCount);
        for (const [tile, value] of Object.entries(plane.renderFlags ?? {})) flags[tile] = value;
        return flags;
    });
    const tiles = scene.planes.map(() => new Map());
    const tileAt = (level, tile) => {
        const plane = tiles[level];
        if (!plane.has(tile)) plane.set(tile, {locs: []});
        return plane.get(tile);
    };
    for (const [level, plane] of scene.planes.entries()) {
        for (const placement of plane.locPlacements ?? plane.locations) {
            const [id, x, y, shape, rotation, , , width = 1, length = 1] = placement;
            if (id < 0) continue;
            const index = x * span + y;
            const loc = {id, packed: (shape & 63) | ((rotation & 3) << 6)};
            const tile = tileAt(level, index);
            if (shape <= 3) tile.wall = loc;
            else if (shape <= 8) tile.wallDecoration = loc;
            else if (shape === 22) tile.floorDecoration = loc;
            else tile.locs.push(loc);

            const type = scene.types[id];
            // Only normal and diagonal normal locs occupy multiple scene tiles.
            const sizeX = shape === 10 || shape === 11 ? (rotation & 1 ? type?.length : type?.width) ?? width : 1;
            const sizeY = shape === 10 || shape === 11 ? (rotation & 1 ? type?.width : type?.length) ?? length : 1;
            const startLevel = shape === 22 ? level : 0;
            for (let sx = x; sx < Math.min(span, x + sizeX); sx++) {
                for (let sy = y; sy < Math.min(span, y + sizeY); sy++) {
                    for (let l = startLevel; l <= level; l++) tileAt(l, sx * span + sy);
                }
            }
        }
    }

    const tilePresenceByLevel = [];
    const tileLocOffsetsByLevel = [];
    const tileLocIdsByLevel = [];
    const tileLocTypeRotByLevel = [];
    const bridgeSurfaceFlags = [];
    for (let level = 0; level < MAX_LEVELS; level++) {
        const present = new Uint8Array(tileCount);
        const surfaces = new Uint8Array(tileCount);
        const offsets = new Uint32Array(tileCount + 1);
        const ids = [], typeRots = [];
        for (let y = 0; y < span; y++) {
            for (let x = 0; x < span; x++) {
                const index = x * span + y;
                const out = y * span + x;
                const bridge = (tileRenderFlags[1]?.[index] & TILE_FLAG_BRIDGE) !== 0;
                const sourceLevel = level + Number(bridge);
                const plane = scene.planes[sourceLevel];
                const tile = tiles[sourceLevel]?.get(index);
                const hasTile = !!tile || plane?.colors?.[index] != null ||
                    plane?.floorTextures?.[index] != null || plane?.overlays?.[index] != null;
                surfaces[index] = Number(level === 0 && bridge && hasTile);
                present[out] = Number(hasTile || (level === 0 && bridge));
                offsets[out] = ids.length;
                if (!tile) continue;
                for (const loc of [tile.wall, tile.wallDecoration, tile.floorDecoration, ...tile.locs]) {
                    if (!loc) continue;
                    let duplicate = false;
                    for (let i = offsets[out]; i < ids.length; i++) {
                        if (ids[i] === loc.id && typeRots[i] === loc.packed) {
                            duplicate = true;
                            break;
                        }
                    }
                    if (duplicate) continue;
                    ids.push(loc.id);
                    typeRots.push(loc.packed);
                }
            }
        }
        offsets[tileCount] = ids.length;
        tileLocOffsetsByLevel.push(offsets);
        tileLocIdsByLevel.push(Int32Array.from(ids));
        tileLocTypeRotByLevel.push(Uint8Array.from(typeRots));
        tilePresenceByLevel.push(present);
        bridgeSurfaceFlags.push(surfaces);
    }
    return {tileRenderFlags, bridgeSurfaceFlags, tilePresenceByLevel,
        tileLocOffsetsByLevel, tileLocIdsByLevel, tileLocTypeRotByLevel};
}

export function applySquareLocs(scene, locs) {
    const models = Object.fromEntries(locs.modelIds.map(id => [id, locs.models[id] ?? scene.models[id]]));
    return {...scene, locRevision: locs.locRevision, sourceCacheKey: undefined,
        planes: scene.planes.map((plane, level) => ({...plane, locations: locs.locations[level],
            minimapLocs: locs.minimapLocs?.[level]})),
        types: locs.types, models,
        textures: {...scene.textures, ...locs.textures},
        textureScrolls: {...scene.textureScrolls, ...locs.textureScrolls}};
}

// A rigid model has the same local vertices and lighting at each placement.
// Merged normals, contouring and animation can change individual vertices.
function rigidModelKey(model) {
    const part = model.parts[0];
    if (model.animated || model.parts.length !== 1 || part.normals || part.contouredY ||
        part.mesh !== part.restMesh) return;
    const [id, , , shape, angle, ids] = model.placement;
    return `${id}:${ids[0]}:${shape}:${angle}`;
}

// The WebGL upload stores expanded vertices. Reuse the first packed model's
// face data while preserving placement order and independent visibility ranges.
function appendTranslated(target, source, start, count, dx, dy, dz) {
    for (let i = start, end = start + count; i < end; i += 9) {
        target.push(source[i] + dx, source[i + 1] + dy, source[i + 2] + dz,
            source[i + 3], source[i + 4], source[i + 5], source[i + 6], source[i + 7], source[i + 8]);
    }
}

export function* addSceneModels(sceneModels, addSceneModel, output, chunkLocal = false) {
    const groupedModels = new Map();
    let localIndex = 0;
    for (const model of sceneModels) {
        const index = chunkLocal ? localIndex++ : model.index;
        const rigid = rigidModelKey(model);
        if (rigid === undefined) {
            addSceneModel(model, index, output);
            continue;
        }
        const key = `${rigid}:${model.lowDetail}:${Math.floor(model.sceneX / 1024)}:${Math.floor(model.sceneZ / 1024)}`;
        const group = groupedModels.get(key);
        if (!group) {
            yield;
            const alpha = output.translucentVertices.length;
            const first = output.sceneryRanges.length;
            addSceneModel(model, index, output);
            const range = output.sceneryRanges[first];
            // Translucent centers and face ordering remain placement-specific.
            if (range && alpha === output.translucentVertices.length) {
                groupedModels.set(key, {range, origin: model.origin});
            }
            continue;
        }
        const {range, origin} = group;
        const dx = model.origin[0] - origin[0], dy = model.origin[1] - origin[1], dz = model.origin[2] - origin[2];
        const start = output.vertices.length;
        appendTranslated(output.vertices, output.vertices, range.start, range.count, dx, dy, dz);
        const farVertices = range.farVertices && [];
        if (farVertices) appendTranslated(farVertices, range.farVertices, 0, range.farVertices.length, dx, dy, dz);
        output.sceneryRanges.push({start, count: range.count, chunk: range.chunk, farVertices});
    }
}

/**
 * Like TSPS, pack in 8x8 chunks after scene models have their final lighting.
 * One square keeps only the fragments from its latest loc-only build.
 */
export function* addSceneModelsByChunk(hashBuffer, sceneBuffer, sceneModels, addSceneModel, layers, cache, squareId, signal) {
    const textureSlots = JSON.stringify([...layers]);
    const byChunk = new Map();
    for (const model of sceneModels) {
        const key = (Math.floor(model.sceneX / 1024) + 16) * 64 + Math.floor(model.sceneZ / 1024) + 16;
        if (!byChunk.has(key)) byChunk.set(key, []);
        byChunk.get(key).push(model);
    }

    const meshSignatures = new Map();
    const modelSignatures = new Map();
    const previous = cache.chunksOf(squareId);
    const next = new Map();
    for (const [key, models] of byChunk) {
        yield;
        signal?.throwIfAborted();
        const parts = [textureSlots];
        for (const model of models) {
            const {type, placement, sceneX, sceneZ, animated, doubleSided} = model;
            parts.push(JSON.stringify([placement, sceneX, sceneZ, animated, doubleSided, model.lowDetail,
                type.groundConforming, type.recolor, type.retexture]));
            const rigid = rigidModelKey(model);
            if (rigid !== undefined) parts.push(model.origin.join(","));
            for (const part of model.parts) {
                let meshSignature = meshSignatures.get(part.mesh);
                if (meshSignature === undefined) {
                    meshSignature = getMeshSignature(hashBuffer, part.mesh);
                    meshSignatures.set(part.mesh, meshSignature);
                }
                let hash = modelSignatures.get(rigid);
                if (hash === undefined) {
                    hash = getModelSignature(hashBuffer, part, rigid === undefined ? undefined : model.origin);
                    if (rigid !== undefined) modelSignatures.set(rigid, hash);
                }
                parts.push(`${meshSignature},${hash}`);
            }
        }
        const signature = parts.join(";");
        const stored = previous?.get(key);
        let fragment = stored?.signature === signature ? stored.fragment : undefined;
        if (!fragment) {
            const output = {vertices: [], translucentVertices: [], animatedLocations: [], translucentLocations: [], sceneryRanges: []};
            yield* addSceneModels(models, addSceneModel, output, true);
            fragment = SceneBuffer.toFragment(output);
        }
        next.set(key, {signature, fragment});
        sceneBuffer.appendFragment(fragment, models.map(model => model.index));
    }
    cache.store(squareId, next);
}

// Models arrive transformed into square space. Reuse simplification across
// translations only when all model-local transforms and face masks agree.
function simplifyPlacement(part, model, simplified) {
    if (part.contouredY || part.hidden?.size || part.mesh.faces.length < 16) {
        return part.hidden?.size ? simplifyFarModel(part, model.origin) : part;
    }
    let variants = simplified.get(part.mesh);
    if (!variants) simplified.set(part.mesh, variants = new Map());
    const key = [model.placement[3], part.orientation, part.mirrored, ...model.type.resize, ...model.type.offset].join(",");
    if (!variants.has(key)) {
        const reduced = simplifyFarModel(part, model.origin);
        variants.set(key, reduced === part ? null : {
            hidden: reduced.hidden,
            points: reduced.points.map((v, i) => v - model.origin[i % 3]),
        });
        return reduced;
    }
    const cached = variants.get(key);
    if (!cached) return part;
    return {...part, hidden: cached.hidden, points: cached.points.map((v, i) => v + model.origin[i % 3])};
}

export function appendFarSceneModels(model, addSceneModel, simplified) {
    const {sceneX, sceneZ, parts} = model;
    const chunk = [Math.floor(sceneX / 1024) * 8, Math.floor(sceneZ / 1024) * 8];
    const output = {chunk, vertices: [], translucentVertices: []};
    if (model.lowDetail) return output;
    if (model.floor || model.type.groundConforming || model.doubleSided) return;
    const reduced = parts.map(part => simplifyPlacement(part, model, simplified));
    if (reduced.every((part, i) => part === parts[i])) return;
    addSceneModel({...model, parts: reduced}, model.index, output, true);
    return output;
}

export class SdMapDataLoader {
    sceneChunkCache = new SceneChunkCache();
    modelHashBuf = new ModelHashBuffer();

    buildGeometry(input, signal) {
        return finishBuild(this.buildGeometrySteps(input, signal));
    }

    *buildGeometrySteps({scene, level, layers, heights, scrollingLayers, locUpdate, instance}, signal) {
        const [x, z] = scene.square.map(value => value * MAP_SQUARE_SIZE);
        const height = (u, v, mapLevel = level) => squareHeight(heights, mapLevel, x + u, z + v, scene);
        const result = buildTileLocData(scene);
        if (locUpdate !== "door") result.objSurfaceHeights = collectObjSurfaceHeights(scene);
        const packByChunk = !instance && locUpdate !== "door"
            ? (buffer, models, addModel) => addSceneModelsByChunk(this.modelHashBuf, buffer, models, addModel, layers,
                this.sceneChunkCache, getMapSquareId(...scene.square), signal)
            : undefined;
        if (locUpdate !== "door") {
            Object.assign(result, yield* makeGeometrySteps(scene, level, layers, height, null, null, undefined, false,
                {includeTerrain: !locUpdate, locGroup: "loc", packByChunk, addSceneModels, appendFarSceneModels}));
            result.scrollBounds = scrollingGeometryBounds(result.geometry.subarray(result.terrainEnd), scrollingLayers);
            if (!locUpdate) {
                result.terrainBounds = result.bounds;
                result.terrainScrollBounds = scrollingGeometryBounds(result.geometry.subarray(0, result.terrainEnd), scrollingLayers);
                indexTerrain(result, scene);
            }
        }
        if (locUpdate !== "loc") {
            result.doors = makeGeometry(scene, level, layers, height, null, null, undefined, false,
                {includeTerrain: false, locGroup: "door", addSceneModels, appendFarSceneModels});
            result.doors.scrollBounds = scrollingGeometryBounds(result.doors.geometry, scrollingLayers);
        }
        return result;
    }

    buildHeightMapTexture({ scene, heights, heightMapSquares }) {
        return loadHeightMapTextureData(scene, heightMapSquares,
            (plane, x, z) => squareHeight(heights, plane, x, z, scene));
    }

    async load(state, input, signal) {
        if (!input.instance) {
            const square = {schema: 5, revision: gameCache.revision, square: [input.mapX, input.mapY], size: 64,
                planes: Array.from({length: 4}, () => ({locations: []})), types: {},
                textureIds: state.textureIds, textureSize: 128, sourceTextureIds: [],
                workerLocs: true, workerShadows: true};
            const materials = await state.floorMaterialsLoader.get(0);
            await state.sceneBuilder.buildSquareTerrain(square, materials, signal);
            return square;
        }
        const {templateChunks, regionX, regionY} = input.instance;
        const steps = state.sceneBuilder.buildInstanceSceneSteps(templateChunks, signal, state.floorMaterials,
            input.locUpdates, (regionX - 6) * 8, (regionY - 6) * 8, input.locUpdate);
        let deadline = performance.now() + 8;
        for (;;) {
            signal?.throwIfAborted();
            const step = await steps.next();
            if (step.done) {
                const scene = step.value;
                scene.locEntities = await addLocEntities(scene, state.sceneBuilder, input.sceneryVars, signal, state.transparentTextures, true, input);
                scene.locTypeLoader = state.sceneBuilder.locTypeLoader;
                return scene;
            }
            if (performance.now() >= deadline) {
                await new Promise(resolve => setTimeout(resolve, 0));
                deadline = performance.now() + 8;
            }
        }
    }
}

// Adapt the destination grid to the same square geometry input as ordinary terrain.
// Heights and blended corner colours can cross both chunk and square boundaries.
export async function instanceTerrainSquares(scene, instance, signal, textureLoader, locUpdate, transparentTextures) {
    const originX = (instance.regionX - 6) * 8, originY = (instance.regionY - 6) * 8;
    const squares = new Map();
    for (let mx = originX >> 6; mx <= (originX + scene.sizeX - 1) >> 6; mx++) {
        for (let my = originY >> 6; my <= (originY + scene.sizeY - 1) >> 6; my++) {
            const planes = [], textureIds = new Set();
            let hasTemplate = false;
            for (let level = 0; level < scene.tileHeights.length; level++) {
                if (locUpdate) {
                    planes.push({});
                    continue;
                }
                const plane = {present: new Uint8Array(4096), heights: new Int32Array(4096), colors: Array(4096).fill(null),
                    underlayCorners: Array(4225).fill(null), overlays: {}, floorTextures: {},
                    renderFlags: {}, locations: [], shadowCorners: []};
                if (scene.tileUnderlays && scene.tileOverlays) plane.floorIds = new Uint32Array(4096);
                planes.push(plane);
                for (let x = -1; x <= 65; x++) {
                    const sx = mx * 64 + x - originX;
                    if (sx < 0 || sx >= scene.sizeX) continue;
                    for (let y = -1; y <= 65; y++) {
                        const sy = my * 64 + y - originY;
                        if (sy < 0 || sy >= scene.sizeY) continue;
                        const shadow = scene.tileLightOcclusions[level][sx][sy];
                        if (shadow) plane.shadowCorners.push([x,y,shadow]);
                        if (x < 0 || x > 64 || y < 0 || y > 64) continue;
                        const hsl = scene.tileModels[level].blended[sx][sy];
                        if (hsl !== -1) plane.underlayCorners[x * 65 + y] = hsl;
                        if (x === 64 || y === 64) continue;
                        const i = x * 64 + y;
                        plane.heights[i] = -scene.tileHeights[level][sx][sy];
                        if (sx === 0 || sy === 0 || sx === scene.sizeX - 1 || sy === scene.sizeY - 1) continue;
                        if ((instance.templateChunks[level]?.[sx >> 3]?.[sy >> 3] ?? -1) === -1) continue;
                        hasTemplate = true;
                        plane.present[i] = 1;
                        if (plane.floorIds) {
                            plane.floorIds[i] = (scene.tileUnderlays[level][sx][sy] << 16) |
                                (scene.tileOverlays[level][sx][sy] & 32767);
                        }
                        const flags = scene.tileRenderFlags[level][sx][sy];
                        if (flags) plane.renderFlags[i] = flags;
                        const model = scene.tileModels[level].tiles.get(sx * scene.sizeY + sy);
                        if (!model) continue;
                        const {underlay: under, overlay: over} = model;
                        if (under) {
                            plane.colors[i] = under[0];
                            if (under[1] != null) plane.floorTextures[i] = under[1];
                        }
                        if (over) plane.overlays[i] = [...over, model.shape, model.rotation, model.secondary];
                        if (under?.[1] != null) textureIds.add(under[1]);
                        if (over?.[1] != null) textureIds.add(over[1]);
                    }
                }
            }
            const square = {square:[mx,my], hasTemplate, planes, textures:{}, textureScrolls:{}, types:{}, models:{},
                objSurfaceHeights: createObjSurfaceHeights()};
            squares.set(square.square.join(","), square);
            if (!locUpdate) Object.assign(square, await textureLoader.squareMaterials(textureIds));
        }
    }
    const sceneBuf = new SceneBuffer(transparentTextures);
    const resolvedModels = new Map();
    for (const [door, records] of [[false, scene.sceneModels], [true, scene.doorSceneModels]]) {
        for (const {placement, model} of records ?? []) {
            if (!door && placement.seqOverride !== -1) continue;
            const models = resolvedModels.get(placement) ?? [];
            models.push({model, door});
            resolvedModels.set(placement, models);
        }
    }
    const doorTextures = new Map();
    for (const loc of scene.locations ?? []) {
        signal?.throwIfAborted();
        const x = originX + loc.x, z = originY + loc.y;
        const key = [x >> 6, z >> 6].join(",");
        const square = squares.get(key);
        if (loc.added) square.hasTemplate = true;
        const plane = square.planes[loc.level];
        (plane.locPlacements ??= []).push([loc.id, x & 63, z & 63, loc.type, loc.rotation, [], undefined, loc.sizeX, loc.sizeY]);
        const type = scene.locTypeLoader?.load(loc.id);
        const door = !(loc.seqOverride >= 0) && type && isDoorLocType(type);
        const models = (resolvedModels.get(loc) ?? []).slice();
        if ((door && locUpdate !== "loc") || (loc.type === 10 && !door && locUpdate !== "door")) {
            for (const part of loc.models) {
                let model = scene.staticModels.get(part.modelKey);
                if (door && model && !model.faceColors3) {
                    model = model.light(model.ambient, model.contrast, -50, -10, -50);
                }
                if (model) models.push({model, door});
            }
        }
        if (type?.supportItems && isObjSurface(loc.type) && loc.seqOverride === undefined) {
            let height = 0;
            for (const part of loc.models) {
                const model = scene.staticModels.get(part.modelKey);
                if (model) for (const y of model.verticesY) height = Math.max(height, -y);
            }
            const width = loc.type === 10 || loc.type === 11 ? loc.sizeX : 1;
            const depth = loc.type === 10 || loc.type === 11 ? loc.sizeY : 1;
            for (let dx = 0; dx < width; dx++) {
                for (let dz = 0; dz < depth; dz++) {
                    const tx = x + dx, tz = z + dz;
                    const surface = squares.get(`${tx >> 6},${tz >> 6}`);
                    if (surface) setObjSurfaceHeight(surface.objSurfaceHeights, loc.heightLevel, tx & 63, tz & 63, height);
                }
            }
        }
        const offsetX = loc.entityX + (originX - square.square[0] * 64) * 128;
        const offsetZ = loc.entityZ + (originY - square.square[1] * 64) * 128;
        const vertices = [], doors = [], alpha = [];
        for (const {model, door} of models) {
            if (door) {
                const textures = doorTextures.get(key) ?? new Set();
                doorTextures.set(key, textures);
                sceneBuf.addModel(model, offsetX, loc.centerHeight, offsetZ, doors, alpha, textures);
            } else if (loc.type === 10) {
                sceneBuf.addOpaqueLoc(model, offsetX, loc.centerHeight, offsetZ, vertices);
            }
        }
        const placement = {id: loc.id, x, z, rotation: loc.rotation, sizeX: loc.sizeX, sizeY: loc.sizeY, shape: loc.type};
        if (vertices.length) {
            (plane.staticLocs ??= []).push({...placement, vertices: Float32Array.from(vertices)});
        }
        if (doors.length || alpha.length) {
            (plane.staticLocs ??= []).push({...placement, door: true,
                vertices: Float32Array.from(doors), alpha: Float32Array.from(alpha)});
        }
    }
    for (const [key, ids] of doorTextures) {
        const square = squares.get(key);
        const materials = await textureLoader.squareMaterials(ids);
        Object.assign(square.textures, materials.textures);
        Object.assign(square.textureScrolls, materials.textureScrolls);
    }
    for (const {placement, geometryKey} of scene.residentLocAnimations ?? []) {
        const x = originX + placement.x, z = originY + placement.y;
        const square = squares.get([x >> 6, z >> 6].join(","));
        (square.locAnimations ??= []).push({geometryKey, resident: true});
    }
    for (const {anim, locs} of scene.locAnimatedGroups ?? []) {
        const packed = sceneBuf.packLocFrames(scene.locAnimationGeometry, anim);
        if (!packed) continue;
        for (const {placement, entity, interactId, preparedOrigin, geometryKey} of locs) {
            const x = originX + placement.x, z = originY + placement.y;
            const square = squares.get([x >> 6, z >> 6].join(","));
            const group = square.locAnimations ??= [];
            const localX = x & 63, localZ = z & 63;
            const rawLevel = placement.level;
            const flags = scene.tileRenderFlags[1][placement.x][placement.y];
            const level = Math.max(0, rawLevel - Number(!!(flags & TILE_FLAG_BRIDGE)));
            const locAnimated = {id: interactId, level, seqId: entity.seqId, frame: 0, skeletal: anim.skeletal,
                x: (localX << 7) + (placement.sizeX << 6), y: (localZ << 7) + (placement.sizeY << 6)};
            const prepared = preparedOrigin && {tileX: localX, tileY: localZ, shape: placement.type,
                rotation: placement.rotation, locId: placement.id};
            group.push({packed, geometryKey, level: rawLevel, id: entity.id, locsAnimated: [locAnimated],
                preparedOrigin: prepared, sourceFrames: anim.sourceFrames,
                key: [x,z,placement.level,entity.id,entity.type,entity.rotation,entity.seqId].join(","),
                offset: [(x & 63) + placement.sizeX / 2 - 32, -placement.centerHeight / 128 - 1.5,
                    (z & 63) + placement.sizeY / 2 - 32], randomStart: entity.seqRandomStart});
        }
    }
    return squares;
}
