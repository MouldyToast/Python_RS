import { compactFarMap } from "./FarMapData.js";
import { getPaletteBrightness } from "../../rs/util/ColorUtil.js";
import { CollisionFlag } from "../../common/CollisionFlag.js";
import { simplifyFarModel } from "./FarScene.js";
import gameCache from "../../game-cache.json" with { type: "json" };
import {loadMinimapBlob} from "../../game/worker/MinimapData.js";
import { collectObjSurfaceHeights, createObjSurfaceHeights, isObjSurface, setObjSurfaceHeight } from "../../rs/scene/ObjSurfaceHeights.js";
import { VarManager } from "../../rs/config/vartype/VarManager.js";
import { EXCLUDED_SEQUENCES } from "../../game/plugins/animationsmoothing/exclusions.js";
import { ModelHashBuffer, getModelHash, getMeshSignature, getModelSignature } from "../buffer/ModelHashBuffer.js";
import { SceneChunkCache } from "./SceneChunkCache.js";
import { ContourGroundType, SceneBuffer, geometryBounds, mergeBounds, indexTerrain } from "../buffer/SceneBuffer.js";
import { BuildSteps, finishBuild } from "../../common/utils/BuildSteps.js";
import { sceneryVisibleOnLevel, squareHeight } from "../../scene_geometry.js";
import { LocModelLoader } from "../../rs/config/loctype/LocModelLoader.js";
import { mergeSceneNormals, scenerySharesNormals } from "../../rs/scene/SceneNormals.js";
import { adjustHslLight, clampModelLight } from "../../rs/util/ColorUtil.js";
import { compressPriority } from "../buffer/VertexBuffer.js";
import { textureCoordinates } from "../../rs/model/TextureMapper.js";
import { embeddedWallDecorationShift, wallDecorationNudge, wallDecorationOffset } from "../../rs/scene/WallDecorationOffset.js";
import { NULL_DRAW_RANGE } from "../DrawRange.js";
import { isRoofLocModelType, isDoorLocType, isLowDetail, getLocPlaneCullLevel, getSceneLocs, isLowDetailInstanceLoc, markRoofGeometry } from "../loc/SceneLocs.js";
import { recordVarReads } from "../../game/worker/MapSquareCache.js";
import { LocEntity } from "../../rs/scene/entity/LocEntity.js";
import { preparedLocSequence, scenerySequence } from "../../rs/scene/LocPacketAnimation.js";
import { getMapSquareId } from "../../rs/map/MapFileIndex.js";
import { npcOwnerMapId } from "../npc/NpcRenderTemplate.js";
import { Scene } from "../../rs/scene/Scene.js";
import { TILE_FACES } from "../../rs/scene/SceneTileModel.js";
import {
    HEIGHT_MAP_LAYERS, MAX_LEVELS, TILE_SURFACE_NONE, getTileSurfaceKind,
} from "../../game/scene/TileSurface.js";

import { TILE_FLAG_BRIDGE } from "../../game/scene/TileRenderFlags.js";

const MAP_SQUARE_SIZE = 64;
const UNITS_TILE_HEIGHT_BASIS = 8;

function extractMinimapIcons(plane, size, border, locTypes, elements, vars) {
    const decorations = new Map();
    for (const [id, x, y, type] of plane?.minimapLocs ?? plane?.locPlacements ?? []) {
        if (type === 22 && x >= border && y >= border && x < size - border && y < size - border) {
            decorations.set(x * size + y, id);
        }
    }
    const icons = [];
    for (const tile of [...decorations.keys()].sort((a, b) => a - b)) {
        let loc = locTypes.load(decorations.get(tile));
        if (loc?.transforms) loc = loc.transform(vars, locTypes);
        if (!(loc?.mapFunctionId >= 0)) continue;
        const element = elements.load(loc.mapFunctionId);
        if (element?.minimapVisible && element.spriteId >= 0) {
            icons.push({localX: Math.floor(tile / size) - border, localY: tile % size - border, spriteId: element.spriteId});
        }
    }
    return icons;
}

export async function loadMinimapData(state, input, imageMissing, signal, sharedScene) {
    const {level, instance, minimapVars, locUpdate} = input;
    const locTypes = state.sceneBuilder.locTypeLoader;
    await Promise.all([locTypes.init(signal), state.mapElementTypeLoader.init(signal)]);
    const {scene, border} = await loadMinimapScene(state, input, signal, sharedScene);
    const vars = VarManager.fromSceneryVars(minimapVars ?? {});
    const endIcons = globalThis.sceneProbe?.span("icons");
    const {result: minimapIcons, reads} = recordVarReads(vars, tracked => scene.planes.map(plane =>
        extractMinimapIcons(plane, scene.size ?? MAP_SQUARE_SIZE, border, locTypes, state.mapElementTypeLoader, tracked)));
    endIcons?.();
    const result = {minimapIcons, reads};
    if (imageMissing && !locUpdate) {
        result.minimapBlobs = [];
        result.minimapPalette = [];
        for (const plane of instance ? [0, 1, 2, 3] : [level]) {
            const {blob, brightness} = await rasterMinimap(state, scene, plane, input.neighbors, border);
            result.minimapBlobs[plane] = blob;
            result.minimapPalette[plane] = brightness;
        }
    }
    return result;
}

async function loadMinimapScene(state, {scene, sceneLocUpdates}, signal, sharedScene) {
    if (sharedScene) {
        const end = globalThis.sceneProbe?.span("minimapScene");
        const view = minimapScene(sharedScene);
        globalThis.sceneProbe?.count("minimap.shared");
        end?.();
        return {scene: view, border: Scene.MAP_SQUARE_BORDER_SIZE};
    }
    if (!sceneLocUpdates) return {scene, border: 0};
    const materials = await state.floorMaterialsLoader.get(0);
    const bordered = await state.sceneBuilder.buildMinimapScene(...scene.square, materials, sceneLocUpdates, signal);
    return {scene: minimapScene(bordered), border: Scene.MAP_SQUARE_BORDER_SIZE};
}

export async function loadMinimap(state, input, signal) {
    const {scene, border} = await loadMinimapScene(state, input, signal);
    return rasterMinimap(state, scene, input.level, input.neighbors, border);
}

async function rasterMinimap(state, scene, level, neighbors, border) {
    const brightness = getPaletteBrightness();
    const blob = await loadMinimapBlob(state.minimapImageRenderer, scene, level, neighbors, border);
    return {blob, brightness};
}

function minimapScene(scene) {
    const size = scene.sizeX;
    const planes = scene.tileModels.map(() => ({colors: [], overlays: {}, underlayCorners: [], renderFlags: {}, locPlacements: []}));
    const bridge = (x, y) => Number(Boolean(scene.tileRenderFlags[1][x][y] & TILE_FLAG_BRIDGE));
    for (const [level, {tiles, blended}] of scene.tileModels.entries()) {
        for (const [index, model] of tiles) {
            const x = Math.floor(index / size), y = index % size;
            const target = planes[level - bridge(x, y)];
            if (!target) continue;
            if (model.underlay) {
                target.colors[index] = model.underlay[0];
                const hsl = blended[x][y];
                if (hsl >= 0) target.underlayCorners[x * (size + 1) + y] = hsl;
            }
            if (model.overlay) target.overlays[index] = [...model.overlay, model.shape, model.rotation, model.secondary];
        }
        for (let x = 0; x < size; x++) {
            for (let y = 0; y < size; y++) {
                const flags = scene.tileRenderFlags[level][x][y];
                if (flags) planes[level].renderFlags[x * size + y] = flags;
            }
        }
    }
    for (const {id, x, y, level, type, rotation} of scene.locations) {
        planes[level - bridge(x, y)]?.locPlacements.push([id, x, y, type, rotation]);
    }
    return {size, planes};
}

export async function loadInstanceMinimapData(state, scene, input) {
    const {regionX, regionY} = input.instance;
    const source = minimapScene(scene);
    return {size: scene.sizeX, x: (regionX - 6) * 8, z: (regionY - 6) * 8, source,
        ...await loadMinimapData(state, {scene: source, instance: true, minimapVars: input.sceneryVars}, true)};
}

export const SCENE_BORDER_SIZE = Scene.MAP_SQUARE_BORDER_SIZE;
export const HEIGHT_MAP_SIZE = MAP_SQUARE_SIZE + SCENE_BORDER_SIZE * 2;

function tileSurfaceKind(square, level, tile) {
    // Scene.applyBridgeLinks shifts tile models down but leaves tileHeights alone.
    const bridge = square.planes[1].renderFlags?.[tile] & 2;
    const plane = square.planes[level + Number(Boolean(bridge))];
    if (!plane) return TILE_SURFACE_NONE;

    const [overlayColor, overlayTexture, shape, rotation] = plane.overlays[tile] ?? [null, null, -1, 0];
    const hasUnderlay = plane.colors[tile] != null || plane.floorTextures[tile] != null;
    const hasOverlay = overlayColor != null || overlayTexture != null;
    return getTileSurfaceKind(shape, rotation, hasUnderlay, hasOverlay);
}

export function loadHeightMapTextureData(scene, squares, height) {
    // The worker transfers the upload buffer. Keep the source border intact.
    if (scene.terrainBorder) return new Int16Array(scene.terrainBorder);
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
    // Repeated frame IDs share the same pose, but retain every playback interval.
    const poses = new Map();
    let deadline = performance.now() + 8;
    for (let frame = 0; frame < count; frame++) {
        signal?.throwIfAborted();
        starts.push(frames.length);
        const length = skeletal ? 1 : Math.max(1, sequence.frameLengths?.[frame] ?? 1);
        const next = frame + 1 < count ? frame + 1 : count - sequence.frameStep;
        const steps = smooth && (sequence.skeletalId ?? -1) < 0 && next >= 0 && next < count &&
            !EXCLUDED_SEQUENCES.has(entity.seqId) ? Math.min(length, 4) : 1;
        for (let step = 0; step < steps; step++) {
            const cycle = Math.round(step * length / steps);
            sourceFrames.push(frame);
            lengths.push(Math.round((step + 1) * length / steps) - cycle);
            const frameId = !smooth && !skeletal ? sequence.frameIds[frame] : undefined;
            const previous = poses.get(frameId);
            if (previous !== undefined) {
                frames.push(frames[previous]);
                framesAlpha.push(framesAlpha[previous]);
                continue;
            }
            const model = await loader.getModelAnimated(type, entity.type, entity.rotation, entity.seqId, frame,
                undefined, cycle / length, next);
            signal?.throwIfAborted();
            if (model && frameId !== undefined) poses.set(frameId, frames.length);
            append(model);
        }
        if (performance.now() >= deadline) {
            await new Promise(resolve => setTimeout(resolve, 0));
            deadline = performance.now() + 8;
        }
    }
    let baseFrame;
    if (!(sequence.frameStep > 0 && sequence.frameStep <= count) || preparedLocSequence(entity.id, entity.type) === entity.seqId) {
        const rest = await loader.getModelAnimated(type, entity.type, entity.rotation, -1, 0);
        signal?.throwIfAborted();
        if (rest) {
            baseFrame = frames.length;
            append(rest);
        }
    }
    return { frames, framesAlpha: framesAlpha.some(range => range[1]) ? framesAlpha : undefined, baseFrame, skeletal, sourceFrames, frameLengths: lengths, frameStep: sequence.frameStep > 0 && sequence.frameStep <= count ? lengths.length - starts[count - sequence.frameStep] : -1 };
}

function animationGroupKey(type, entity) {
    return [type.id, entity.type, entity.rotation, entity.seqId].join(",");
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
            const loc = {placement, part: entity, entity: animatedEntity, interactId: type.id, preparedOrigin: prepared === undefined
                ? undefined : {tileX: entity.tileX, tileY: entity.tileY, shape: entity.type}};
            resolved.push(loc);
            if (!isDoor && animatedEntity.seqId !== -1 && type.models?.[entity.type]?.length) {
                const key = animationGroupKey(type, animatedEntity);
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

export function sceneryOrientations(shape, angle) {
    const reverse = (angle + 2) & 3;
    switch (shape) {
        case 2: return [angle + 4, (angle + 1) & 3];
        case 6: return [angle + 4];
        case 7: return [reverse + 4];
        case 8: return [angle + 4, reverse + 4];
        default: return [angle];
    }
}

// The padded grid stores signed cache heights. Match the surface texture
// and keep the existing clamped fallback outside the six-tile border.
function heightSampler(scene, level, heights, sharedScene) {
    const [x, z] = scene.square.map(value => value * MAP_SQUARE_SIZE);
    return (u, v, mapLevel = level) => {
        if (sharedScene) {
            const sx = Math.floor(u) + SCENE_BORDER_SIZE, sy = Math.floor(v) + SCENE_BORDER_SIZE;
            if (sx >= 0 && sy >= 0 && sx < sharedScene.sizeX && sy < sharedScene.sizeY)
                return Math.abs(sharedScene.tileHeights[mapLevel][sx][sy]) / 128;
        }
        return squareHeight(heights, mapLevel, x + u, z + v, scene);
    };
}

function wallOffsets(scene, level) {
    const {locations} = scene.planes[level];
    const wallDisplacements = new Map();
    const diagonalWalls = new Map();
    for (const [id, x, z, shape, rotation, , baseId = id, mapLevel = level] of locations) {
        const tile = (mapLevel * 64 + x) * 64 + z;
        const displacement = (scene.types[baseId] ?? scene.types[id]).decorDisplacement ?? 16;
        if (shape <= 3) wallDisplacements.set(tile, displacement);
        if (shape === 9 && !diagonalWalls.has(tile)) diagonalWalls.set(tile, { rotation, displacement });
    }
    return {wallDisplacements, diagonalWalls};
}

function decorationOffset(shape, angle, displacement = 16, wall) {
    const [dx, dz] = wallDecorationOffset(shape, angle, displacement);
    const [nx, nz] = wallDecorationNudge(shape, angle);
    const [sx, sz] = embeddedWallDecorationShift(shape, angle, wall);
    return [dx + nx + sx, dz + nz + sz];
}

function centerHeight(x, z, height) {
    const west = Math.floor(x), east = Math.ceil(x), south = Math.floor(z), north = Math.ceil(z);
    return (height(west, south) + height(east, south) + height(west, north) + height(east, north)) / 4;
}

export function makeGeometry(...args) {
    return finishBuild(makeGeometrySteps(...args));
}

export function* makeGeometrySteps(scene, level, layers, height, onlyPlacement = null, transparentTextures,
    {includeTerrain = true, farOnly = false, sharedScene, locGroup = "all", allPlanes = false, packByChunk, addSceneModels, appendFarSceneModels, scrollingLayers, minimizeDrawCalls = false, modelHashBuf = new ModelHashBuffer(), roofCutawayGeometry = false, instance = false, worldEntity = false} = {}) {
    const { locations } = scene.planes[level];
    const buffer = new SceneBuffer();
    const vertices = [];
    const roofLocPlanes = roofCutawayGeometry ? new Uint8Array(MAP_SQUARE_SIZE ** 2) : undefined;
    const cornerSamplers = new Map();
    const drawRanges = [];
    if (onlyPlacement === null && includeTerrain) {
        const endPack = globalThis.sceneProbe?.span("terrainPack");
        const terrainLevels = allPlanes ? scene.planes.map((_, index) => index) : [level];
        for (const terrainLevel of terrainLevels) {
            drawRanges.push(...yield* buffer.addTerrainSteps(scene, terrainLevel, layers, height, vertices,
                cornerSamplers, roofCutawayGeometry, allPlanes, level, instance, !worldEntity, sharedScene));
        }
        endPack?.();
    }
    const terrainEnd = vertices.length;
    const floor = addSceneModels && includeTerrain ? Float32Array.from(vertices) : undefined;
    if (floor) vertices.length = 0;
    const staticLocRanges = [];
    const sceneryRanges = [];
    const translucentVertices = [];
    const translucentLocations = [];
    const appendStatic = (target, packed, textureIds) => {
        if (!textureIds) {
            for (const value of packed) target.push(value);
            return;
        }
        for (let i = 0; i < packed.length; i += 9) {
            const encoded = packed[i + 8];
            const texture = Math.floor(encoded);
            target.push(...packed.subarray(i, i + 8),
                texture >= 0 ? (layers.get(texture) ?? -1) + encoded - texture : encoded);
        }
    };
    if (onlyPlacement === null) {
        const staticLocs = instance ? scene.planes.flatMap(plane => plane.staticLocs ?? []) : scene.planes[level].staticLocs ?? [];
        if (roofLocPlanes && locGroup !== "door") {
            for (const {shape, width, length, ...anchor} of scene.animatedRoofLocs ?? []) {
                markRoofGeometry(roofLocPlanes, anchor, shape, width, length);
            }
        }
        for (const {vertices: packed, alpha, door, textureIds = door, sceneModel: model, ...placement} of staticLocs) {
            if (locGroup !== "all" && !!door !== (locGroup === "door")) continue;
            const sceneModel = model && {...model, roofTile: roofCutawayGeometry && model.planeCullLevel > 0 ? model.roofTile : undefined};
            staticLocRanges.push({...placement, first: vertices.length / 9, count: packed.length / 9});
            if (sceneModel && roofLocPlanes && (packed.length || alpha?.length)) {
                markRoofGeometry(roofLocPlanes, sceneModel, placement.shape, placement.sizeX, placement.sizeY);
            }
            if (packed.length) sceneryRanges.push({start: vertices.length, count: packed.length, sceneModel});
            appendStatic(vertices, packed, textureIds);
            if (alpha?.length) {
                const start = translucentVertices.length;
                appendStatic(translucentVertices, alpha, textureIds);
                const center = [0, 0, 0];
                for (let i = 0; i < alpha.length; i += 9) {
                    for (let axis = 0; axis < 3; axis++) center[axis] += alpha[i + axis];
                }
                translucentLocations.push({start, count: alpha.length, center: center.map(sum => sum * 9 / alpha.length), sceneModel});
            }
        }
    }
    const animatedLocations = [];
    const belongsToGroup = ([id, , , , , , , , seqOverride]) => locGroup === "all" ||
        (!(seqOverride >= 0) && isDoorLocType(scene.types[id])) === (locGroup === "door");
    const {wallDisplacements, diagonalWalls} = sharedScene?.walls ?? wallOffsets(scene, level);
    const locModelLoader = sharedScene?.models ?? new LocModelLoader();
    function preparePlacement(placement, shared = false, source = scene) {
        const parts = [];
        const [id, x, z, shape, angle, modelIds, baseId = id, mapLevel = level, seqOverride] = placement;
        const cornerHeight = cornerSamplers.get(mapLevel) ?? ((x, z) => height(x, z, mapLevel));
        const type = source.types[id];
        const footprint = source.types[baseId] ?? type;
        const [width, length] = angle % 2 ? [footprint.length, footprint.width] : [footprint.width, footprint.length];
        const centerX = x + width / 2, centerZ = z + length / 2;
        let cx = centerX, cz = centerZ;
        if (shape >= 4 && shape <= 8) {
            const tile = (mapLevel * 64 + x) * 64 + z;
            const [dx, dz] = decorationOffset(shape, angle, wallDisplacements.get(tile), diagonalWalls.get(tile));
            cx += dx / 128;
            cz += dz / 128;
        }
        const animated = scenerySequence(baseId, shape, type, footprint, seqOverride).seqId >= 0;
        // Sample the grid points around the center of the rotated footprint.
        const base = centerHeight(centerX, centerZ, cornerHeight);
        // Scene.getDeltaHeight uses the placement's anchor tile even when the
        // rendered model height is sampled at the center of a larger footprint.
        const mergeYShift = shared ? Math.ceil(128 * (cornerHeight(x, z) + cornerHeight(x + 1, z) +
            cornerHeight(x, z + 1) + cornerHeight(x + 1, z + 1)) / 4) - base * 128 : 0;
        const origin = [cx - 32, base - 1.5, cz - 32];
        const scaleY = type.resize[1], offsetY = type.offset[1];
        const contourLimit = type.contourLimit ?? 0;
        for (const orientation of sceneryOrientations(shape, angle)) {
            let minModelY = 0;
            if (contourLimit) {
                for (const modelId of modelIds) {
                    const coordinates = source.models[modelId].vertices;
                    for (let i = 1; i < coordinates.length; i += 3) {
                        const y = coordinates[i];
                        minModelY = Math.min(minModelY, Math.trunc(y * scaleY / 128) + offsetY);
                    }
                }
            }
            for (const modelId of modelIds) {
                const mesh = source.models[modelId];
                const {mirrored, points, lighting, local} = locModelLoader.getSceneModel(
                    mesh, type, shape, orientation, origin, shared);
                const contouredY = type.contourGround || contourLimit ? new Float64Array(points.length / 3) : null;
                if (contouredY) {
                    for (let i = 0; i < points.length; i += 3) {
                        contouredY[i / 3] = points[i + 1];
                        const modelY = (base - 1.5 - points[i + 1]) * 128;
                        let weight = 1;
                        if (contourLimit) {
                            const ratio = ((modelY << 16) / minModelY) | 0;
                            if (ratio >= contourLimit) continue;
                            weight = (contourLimit - ratio) / contourLimit;
                        }
                        const px = points[i] + 32 - (cx - centerX);
                        const pz = points[i + 2] + 32 - (cz - centerZ);
                        const tileX = Math.floor(px), tileZ = Math.floor(pz);
                        const u = px - tileX, v = pz - tileZ;
                        // The cache renderer rounds downward at each step in its Y-down space.
                        const south = Math.ceil(128 * (cornerHeight(tileX, tileZ) * (1 - u) +
                            cornerHeight(tileX + 1, tileZ) * u));
                        const north = Math.ceil(128 * (cornerHeight(tileX, tileZ + 1) * (1 - u) +
                            cornerHeight(tileX + 1, tileZ + 1) * u));
                        const sampled = Math.ceil(south * (1 - v) + north * v);
                        // The contoured model stores the result as a signed integer in Y-down units.
                        const vertexY = Math.trunc(modelY + (base * 128 - sampled) * weight);
                        contouredY[i / 3] = base - 1.5 - vertexY / 128;
                    }
                }
                parts.push({
                    mesh, points, restPoints: points, local, mirrored, contouredY, orientation, mergeYShift,
                    normals: shared ? lighting : null,
                    lights: lighting,
                    hidden: shared ? new Set() : null,
                });
            }
        }
        return {
            parts, type, animated, x, z, level: mapLevel, sceneX: cx * 128, sceneZ: cz * 128,
            origin,
            planeCullLevel: source === scene ? getLocPlaneCullLevel(scene, mapLevel, x, z, shape) : mapLevel,
            lowDetail: source === scene && isLowDetail(scene.planes[mapLevel], x, z, type, shape),
            floor: shape === 22, corner: shape === 2,
            width: shape === 10 || shape === 11 ? width : 1,
            length: shape === 10 || shape === 11 ? length : 1,
        };
    }

    const sharedPlacements = new Map();
    if (onlyPlacement === null) {
        function sharesNormals([id, , , shape, , , baseId = id]) {
            return baseId === id && scenerySharesNormals(scene.types[id], shape);
        }

        const endModels = globalThis.sceneProbe?.span("mergeModelPrep");
        for (const [index, placement] of locations.entries()) {
            if (belongsToGroup(placement) && sharesNormals(placement)) sharedPlacements.set(index, preparePlacement(placement, true));
        }
        if (sharedPlacements.size) {
            const neighbors = [...sharedPlacements.values()];
            const adjacentLevels = new Set(neighbors.flatMap(({ level }) => [level - 1, level + 1]));
            adjacentLevels.delete(level); // This plane has already been resolved.
            for (const mapLevel of adjacentLevels) {
                for (const [id, x, z, shape, angle, models] of scene.planes[mapLevel]?.locations ?? []) {
                    // Visible placements already appear in the resolved list.
                    if (sceneryVisibleOnLevel(scene, level, mapLevel, x * 64 + z)) continue;
                    const placement = [id, x, z, shape, angle, models, id, mapLevel];
                    if (belongsToGroup(placement) && sharesNormals(placement)) neighbors.push(preparePlacement(placement, true));
                }
            }
            for (const border of scene.normalBorders ?? []) {
                for (const placement of border.locations) neighbors.push(preparePlacement(placement, true, border));
            }
            endModels?.();
            const endNormals = globalThis.sceneProbe?.span("normals");
            mergeSceneNormals(neighbors);
            endNormals?.();
        } else endModels?.();
    }

    const modelHashes = new WeakMap();
    const commandModels = new WeakMap();
    function sceneryCommandModel(model) {
        const cached = commandModels.get(model);
        if (cached) return cached;
        const {level, planeCullLevel, sceneX, sceneZ, lowDetail, doubleSided, type, parts} = model;
        const shape = model.placement[3];
        const modelKey = parts.map(part => {
            let hash = modelHashes.get(part.lights);
            if (hash === undefined) {
                hash = getModelHash(modelHashBuf, part, type);
                modelHashes.set(part.lights, hash);
            }
            return hash;
        }).join(",");
        const command = {
            level, planeCullLevel, lowDetail, doubleSided, modelKey, sceneX, sceneZ, y: model.origin[1],
            interactId: model.placement[0],
            roofTile: roofCutawayGeometry && planeCullLevel > 0 ? [model.x, model.z] : undefined,
            chunk: [Math.floor(sceneX / 1024) * 8, Math.floor(sceneZ / 1024) * 8],
            priority: shape === 22 ? 3 : shape >= 4 && shape <= 8 ? 10 : 1,
            forceMerge: !!type.contourLimit || (type.groundConforming && !type.contourGround),
            contourGround: type.contourGround ? ContourGroundType.VERTEX : ContourGroundType.CENTER_TILE,
        };
        commandModels.set(model, command);
        return command;
    }

    function* sceneModels() {
        for (const [index, placement] of locations.entries()) {
            if (onlyPlacement !== null ? index !== onlyPlacement : !belongsToGroup(placement)) continue;
            const model = sharedPlacements.get(index) ?? preparePlacement(placement);
            const sceneModel = {...model, index, placement, doubleSided: placement[3] >= 12 && placement[3] <= 21};
            if (farOnly) {
                if (model.animated || model.lowDetail) continue;
                if (!model.floor && !model.type.groundConforming && !sceneModel.doubleSided) {
                    sceneModel.parts = model.parts.map(part => simplifyPlacement(part, sceneModel, simplified));
                }
            }
            if (roofLocPlanes && model.planeCullLevel > 0 && model.parts.length) {
                markRoofGeometry(roofLocPlanes, sceneryCommandModel(sceneModel), placement[3], model.width, model.length);
            }
            yield sceneModel;
        }
    }

    const simplified = new Map();
    const contourCandidates = new WeakSet();
    function* buildModels(models, addModel, output, chunkLocal) {
        if (minimizeDrawCalls) {
            yield* addSceneModels(models, addModel, output, chunkLocal);
            return;
        }
        const list = Array.isArray(models) ? models : [...models];
        const needsVertexContour = model => !model.animated && model.type.contourGround && !model.type.contourLimit;
        if (!list.some(needsVertexContour)) {
            yield* addSceneModels(list, addModel, output, chunkLocal);
            return;
        }
        const totals = new Map();
        // A group's full faces bound the faces in either pass. Avoid saving
        // model-local Y for chunks that cannot reach the instancing threshold.
        for (const model of list) {
            if (model.animated) continue;
            const command = sceneryCommandModel(model);
            if (command.forceMerge) continue;
            const key = sceneryModelKey(command);
            const count = model.parts.reduce((total, part) => total + part.mesh.faces.length / 4, 0);
            totals.set(key, (totals.get(key) ?? 0) + count);
        }
        for (const model of list) {
            if (needsVertexContour(model) && totals.get(sceneryModelKey(sceneryCommandModel(model))) >= MERGE_INSTANCED_FACES) {
                contourCandidates.add(model);
            }
        }
        yield* addSceneModels(list, addModel, output, chunkLocal);
    }

    function addSceneModel(model, index, {vertices, translucentVertices, animatedLocations, translucentLocations, sceneryRanges}, far = false) {
        const {parts, type, animated, doubleSided} = model;
        const opaqueStart = vertices.length;
        const translucentStart = translucentVertices.length;
        const translucentFaces = [];
        const opaqueY = [Infinity, -Infinity], alphaY = [Infinity, -Infinity];
        const keepRestY = !far && contourCandidates.has(model);
        const opaqueRestY = keepRestY ? [] : undefined;
        const alphaRestY = keepRestY ? [] : undefined;
        for (const { mesh, points, restPoints, mirrored, lights, contouredY, hidden } of parts) {
            // TSPS ModelData.mirror swaps the first and third face indices after reflecting Z.
            const vertexOrder = mirrored ? [2, 1, 0] : [0, 1, 2];
            for (let i = 0; i < mesh.faces.length; i += 4) {
                if (mesh.hiddenFaces?.[i / 4] || hidden?.has(i / 4)) continue;
                const priority = mesh.facePriorities?.[i / 4] ?? 0;
                const opacity = mesh.faceOpacities?.[i / 4] ?? 255;
                const a = mesh.faces[i] * 3, b = mesh.faces[i + 1] * 3, c = mesh.faces[i + 2] * 3;
                const color = mesh.faces[i + 3];
                const packed = type.recolor[color] ?? color;
                // Cache alpha 254 is TSPS render type 3 for untextured faces.
                const constantShade = color === 128 && mesh.faceOpacities?.[i / 4] === 2;
                const material = mesh.materials[i / 4];
                const textureId = material && (type.retexture[material[0]] ?? material[0]);
                const translucent = opacity < 255 || (transparentTextures
                    ? transparentTextures.has(textureId) : animated && mesh.hasFaceSkins);
                const faceVertices = translucent ? [] : vertices;
                const layer = layers.get(textureId) ?? -1;
                const face = [a, b, c];
                const uvs = layer < 0 ? [[0, 0], [0, 0], [0, 0]] :
                    textureCoordinates(restPoints, face, material.slice(1), mirrored);
                const faceStart = faceVertices.length;
                const restY = translucent ? (keepRestY ? [] : undefined) : opaqueRestY;
                const restStart = restY?.length;
                for (let corner = 0; corner < 3; corner++) {
                    const vertex = vertexOrder[corner];
                    const index = face[vertex];
                    const light = lights.light(i / 4, index / 3);
                    const textureShade = clampModelLight(light) / 128;
                    const litHsl = adjustHslLight(packed, light);
                    // A negative red component marks packed HSL in the existing colour slot.
                    const shade = layer < 0 ? [-1 - (constantShade ? 128 : litHsl), 0, 0]
                        : [textureShade, textureShade, textureShade];
                    const packedLayer = layer + (transparentTextures ? compressPriority(priority) : priority & 7) / 8 + (255 - opacity) / 2048;
                    const u = uvs[vertex][0];
                    const v = uvs[vertex][1];
                    const y = points[index + 1];
                    restY?.push(y - model.origin[1]);
                    if (onlyPlacement === null && !animated && !far) {
                        const bounds = translucent ? alphaY : opaqueY;
                        const modelY = y - model.origin[1];
                        bounds[0] = Math.min(bounds[0], modelY);
                        bounds[1] = Math.max(bounds[1], modelY);
                    }
                    faceVertices.push(points[index], contouredY?.[index / 3] ?? y,
                        points[index + 2], ...shade, u, v, packedLayer);
                }
                if (doubleSided) {
                    for (const offset of [18, 9, 0]) {
                        const start = faceStart + offset;
                        faceVertices.push(...faceVertices.slice(start, start + 9));
                        if (restY) restY.push(restY[restStart + offset / 9]);
                    }
                }
                if (translucent) translucentFaces.push({ priority, vertices: faceVertices, restY });
            }
        }
        translucentFaces.sort((a, b) => a.priority - b.priority);
        for (const face of translucentFaces) {
            translucentVertices.push(...face.vertices);
            if (alphaRestY) alphaRestY.push(...face.restY);
        }
        if (far) return;
        const count = translucentVertices.length - translucentStart;
        const detail = !farOnly && onlyPlacement === null && !animated
            ? appendFarSceneModels?.(model, addSceneModel, simplified) : undefined;
        const sceneModel = onlyPlacement === null && !animated ? sceneryCommandModel(model) : undefined;
        const roofRange = onlyPlacement === null && (allPlanes || roofCutawayGeometry) && roofRangeModel(sceneModel ?? sceneryCommandModel(model), allPlanes);
        if (onlyPlacement === null && vertices.length > opaqueStart) {
            sceneryRanges.push({start: opaqueStart, count: vertices.length - opaqueStart,
                chunk: detail?.chunk, farVertices: detail?.vertices, sceneModel, ...roofRange, localY: sceneModel && opaqueY,
                restY: opaqueRestY && Float32Array.from(opaqueRestY)});
        }
        if (onlyPlacement === null && locGroup !== "door" && animated && (vertices.length > opaqueStart || count)) {
            animatedLocations.push({ index, opaqueStart, opaqueCount: vertices.length - opaqueStart,
                translucentStart, translucentCount: count,
                ...roofRange });
        }
        if (count) {
            const center = [0, 0, 0];
            for (let i = translucentStart; i < translucentVertices.length; i += 9) {
                for (let axis = 0; axis < 3; axis++) center[axis] += translucentVertices[i + axis];
            }
            translucentLocations.push({start: translucentStart, count, center: center.map(sum => sum * 9 / count),
                chunk: detail?.chunk, farVertices: detail?.translucentVertices, sceneModel, ...roofRange, localY: sceneModel && alphaY,
                restY: alphaRestY && Float32Array.from(alphaRestY)});
        }
    }
    const heightBounds = new Map();
    function getHeightBounds(plane) {
        if (!heightBounds.has(plane)) {
            let min = Infinity, max = -Infinity;
            for (let x = -SCENE_BORDER_SIZE; x <= MAP_SQUARE_SIZE + SCENE_BORDER_SIZE; x++) {
                for (let z = -SCENE_BORDER_SIZE; z <= MAP_SQUARE_SIZE + SCENE_BORDER_SIZE; z++) {
                    const y = height(x, z, plane) - 1.5;
                    min = Math.min(min, y);
                    max = Math.max(max, y);
                }
            }
            heightBounds.set(plane, [min, max]);
        }
        return heightBounds.get(plane);
    }
    const output = {vertices, translucentVertices, animatedLocations, translucentLocations, sceneryRanges};
    if (!addSceneModels) {
        for (const model of sceneModels()) addSceneModel(model, model.index, output);
        const geometry = new Float32Array(vertices.length + translucentVertices.length);
        geometry.set(vertices);
        geometry.set(translucentVertices, vertices.length);
        return {geometry, floor: geometry.subarray(0, terrainEnd), terrainEnd, drawRanges, opaqueEnd: vertices.length, bounds: geometryBounds(geometry),
            sceneryRanges, translucentLocations, animatedLocations, roofLocPlanes};
    }

    function buildChunk({vertices, translucentVertices, sceneryRanges, translucentLocations, animatedLocations}) {
        const chunk = new SceneBuffer();
        function buildDrawRanges(commands, points) {
            const models = [], ungrouped = [];
            let bounds = null, scrollBounds = scrollingGeometryBounds(points, scrollingLayers);
            for (const {sceneModel, localY, restY, farVertices, ...command} of commands) {
                const range = {...command, ...roofRangeModel(sceneModel, allPlanes),
                    bounds: geometryBounds(points, command.start, command.count)};
                bounds = mergeBounds(bounds, range.bounds);
                if (farVertices) {
                    range.lod = {start: 0, count: farVertices.length, bounds: geometryBounds(farVertices)};
                    scrollBounds = mergeBounds(scrollBounds, scrollingGeometryBounds(farVertices, scrollingLayers));
                }
                if (sceneModel) models.push({...sceneModel, roofTile: range.roofTile, localY, restY, range, farVertices});
                else {
                    // A missing sequence still needs its rest pose. Keep it independently
                    // addressable so installing an animation hides exactly this placement.
                    range.native = chunk.addSceneryDrawCommand([{range}], points, false, false);
                    ungrouped.push(range);
                }
            }
            const grouped = createModelGroups(models, chunk, points, minimizeDrawCalls, getHeightBounds, farOnly);
            return {ranges: {...grouped, ungrouped}, bounds, scrollBounds};
        }
        const opaque = buildDrawRanges(sceneryRanges, vertices);
        const alpha = buildDrawRanges(translucentLocations, translucentVertices);
        return SceneBuffer.toFragment(chunk, {opaque: opaque.ranges, alpha: alpha.ranges, animatedLocations,
            opaqueLength: vertices.length, alphaLength: translucentVertices.length,
            bounds: mergeBounds(opaque.bounds, alpha.bounds), scrollBounds: mergeBounds(opaque.scrollBounds, alpha.scrollBounds)});
    }

    if (packByChunk) {
        if (vertices.length || translucentVertices.length) buffer.appendFragment(buildChunk(output));
        yield* packByChunk(buffer, sceneModels(), addSceneModel, buildModels, buildChunk);
    } else {
        yield* buildModels(sceneModels(), addSceneModel, output);
        if (vertices.length || translucentVertices.length) buffer.appendFragment(buildChunk(output));
    }
    const endBuffers = globalThis.sceneProbe?.span("locFinalize");
    const packed = buffer.buildLocGeometryData();
    endBuffers?.();
    return {...packed, floor, drawRanges, staticLocRanges, roofLocPlanes};
}

const MERGE_INSTANCED_FACES = 3000;

function roofRangeModel(model, allPlanes) {
    return model && (allPlanes || model.roofTile) ? {roofTile: model.roofTile, planeCullLevel: model.planeCullLevel} : undefined;
}

function sceneryModelKey(model) {
    return `${model.modelKey}:${Number(model.doubleSided)}:${model.chunk.join(":")}`;
}

function createModelGroups(sceneModels, buffer, geometry, minimizeDrawCalls, getHeightBounds, farOnly) {
    const merged = new Map(), instanced = new Map(), lod = new Map(), byModel = new Map();
    for (const model of sceneModels) {
        const key = sceneryModelKey(model);
        const models = byModel.get(key);
        if (models) models.push(model);
        else byModel.set(key, [model]);
    }
    const add = (groups, key, model, heightRange) => {
        const group = groups.get(key);
        if (group) group.models.push(model);
        else groups.set(key, {chunk: model.chunk, models: [model], heightRange,
            ...roofRangeModel(model, model.range.planeCullLevel !== undefined)});
    };
    for (const [modelKey, models] of byModel) {
        const byPlane = new Map();
        const instances = models.filter(model => !model.forceMerge && !model.prepacked);
        const planeKey = model => `${model.level}:${model.planeCullLevel}`;
        for (const model of instances) {
            const key = planeKey(model);
            byPlane.set(key, (byPlane.get(key) ?? 0) + 1);
        }
        const first = instances[0];
        const faces = first ? first.range.count / (first.doubleSided ? 54 : 27) : 0;
        const merge = minimizeDrawCalls || ![...byPlane.values()].some(count => count > 1) ||
            instances.length * faces < MERGE_INSTANCED_FACES;
        for (const model of models) {
            const plane = planeKey(model);
            const tileKey = model.roofTile ? ":" + model.roofTile.join(":") : "";
            const key = `${plane}${tileKey}:${model.priority}:${model.chunk.join(":")}`;
            if (farOnly) {
                add(lod, key, model);
                continue;
            }
            const mergeModel = merge || model.forceMerge || model.prepacked || byPlane.get(plane) === 1;
            if (mergeModel) add(merged, `${key}:${Number(model.lowDetail)}`, model);
            else {
                const [minHeight, maxHeight] = getHeightBounds(model.level);
                const [minY, maxY] = model.localY;
                add(instanced, `${modelKey}:${plane}${tileKey}`, model, [minHeight + minY, maxHeight + maxY]);
            }
            if (!model.lowDetail && (model.range.lod ?? model.range).count) add(lod, key, model);
        }
    }
    const drawRanges = (groups, distant) => Array.from(groups.values(),
        group => buffer.addModelGroup(group, geometry, distant));
    return {full: [...drawRanges(instanced, false), ...drawRanges(merged, false)], lod: drawRanges(lod, true)};
}

// A rigid model has the same local vertices and lighting at each placement.
// Merged normals, contouring and animation can change individual vertices.
function rigidModelKey(model) {
    const part = model.parts[0];
    if (model.animated || model.parts.length !== 1 || part.normals || part.contouredY) return;
    const [id, , , shape, angle, ids] = model.placement;
    return `${id}:${ids[0]}:${shape}:${angle}`;
}

// Reuse lit face attributes within one chunk before packing its commands.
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
        const key = `${rigid}:${model.level}:${model.planeCullLevel}:${model.lowDetail}:${Math.floor(model.sceneX / 1024)}:${Math.floor(model.sceneZ / 1024)}`;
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
        output.sceneryRanges.push({start, count: range.count, chunk: range.chunk, farVertices,
            sceneModel: {...range.sceneModel, sceneX: model.sceneX, sceneZ: model.sceneZ, y: model.origin[1],
                roofTile: range.sceneModel?.roofTile ? [model.x, model.z] : undefined}, localY: range.localY});
    }
}

// As in TSPS, one scratch buffer per worker. A yield runs only between
// chunks. Every retained signature owns its exact slice.
let signatureScratch = new Float64Array(1024);

function chunkSignature(models, layout, stored, hashBuffer, meshSignatures, modelSignatures) {
    const previous = stored?.signature;
    // Compatible v1 records keep the original joined signature. Compare it
    // once, then carry the numeric representation in the worker cache.
    const legacy = typeof previous === "string" ? [layout.slots] : undefined;
    let reason = stored && !legacy && stored.layout?.slots !== layout.slots ? "layout" : undefined;
    let at = 0;
    const put = value => {
        if (at === signatureScratch.length) {
            const next = new Float64Array(at * 2);
            next.set(signatureScratch);
            signatureScratch = next;
        }
        signatureScratch[at++] = value == null ? -Infinity : Number(value);
    };
    // Attribute the first difference without keeping per-model traces.
    function compare(start, category) {
        if (!stored || legacy || reason) return;
        for (let i = start; i < at; i++) {
            if (previous[i] !== signatureScratch[i]) {
                reason = category;
                return;
            }
        }
    }
    function mapping(values) {
        const keys = Object.keys(values ?? {});
        put(keys.length);
        for (const key of keys) {
            put(key);
            put(values[key]);
        }
    }
    for (const model of models) {
        const {type, placement, sceneX, sceneZ, animated, doubleSided} = model;
        const rigid = rigidModelKey(model);
        if (legacy) {
            legacy.push(JSON.stringify([placement, sceneX, sceneZ, animated, doubleSided, model.lowDetail,
                model.planeCullLevel, type.groundConforming, type.contourGround, type.recolor, type.retexture]));
            if (rigid !== undefined) legacy.push(model.origin.join(","));
        }
        const start = at;
        put(placement.length);
        for (let i = 0; i < placement.length; i++) {
            if (i === 5) {
                put(placement[i].length);
                for (const id of placement[i]) put(id);
            } else put(placement[i]);
        }
        put(sceneX); put(sceneZ); put(animated); put(doubleSided);
        put(model.lowDetail); put(model.planeCullLevel);
        put(type.groundConforming); put(type.contourGround); put(type.contourLimit);
        put(rigid !== undefined);
        if (rigid !== undefined) for (const value of model.origin) put(value);
        put(model.parts.length);
        compare(start, "placement");
        const material = at;
        mapping(type.recolor);
        mapping(type.retexture);
        compare(material, "material");
        for (const part of model.parts) {
            let mesh = meshSignatures.get(part.mesh);
            if (mesh === undefined) {
                mesh = getMeshSignature(hashBuffer, part.mesh);
                meshSignatures.set(part.mesh, mesh);
            }
            let lit = modelSignatures.get(rigid);
            if (lit === undefined) {
                lit = getModelSignature(hashBuffer, part, rigid === undefined ? undefined : model.origin);
                if (rigid !== undefined) modelSignatures.set(rigid, lit);
            }
            if (legacy) legacy.push(`${mesh},${lit}`);
            put(mesh);
            compare(at - 1, "mesh");
            put(lit);
            compare(at - 1, "litTransform");
        }
    }
    if (legacy) {
        if (previous !== legacy.join(";")) reason = previous.startsWith(layout.slots + ";") ? "legacy" : "layout";
    } else if (stored && previous.length !== at) reason ??= "placement";
    const match = !!stored && !reason;
    if (reason) globalThis.sceneProbe?.count("chunk.reject." + reason);
    const signature = match && !legacy ? previous : signatureScratch.slice(0, at);
    return {signature, match};
}

/**
 * Like TSPS, pack in 8x8 chunks after scene models have their final lighting.
 * One square keeps only the fragments from its latest loc-only build.
 */
export function* addSceneModelsByChunk(hashBuffer, sceneBuffer, sceneModels, addSceneModel, layers, cache, squareId, signal, minimizeDrawCalls, buildModels, roofCutawayGeometry, allPlanes, transparentTextures, buildChunk, scrollingLayers) {
    const textureSlots = JSON.stringify([!!minimizeDrawCalls, !!roofCutawayGeometry, !!allPlanes, [...scrollingLayers ?? []],
        Array.from(layers, ([id, slot]) => [id, slot, transparentTextures?.has(id)])]);
    // This iteration also prepares models that do not merge normals.
    const endGroups = globalThis.sceneProbe?.span("modelGroups");
    const byChunk = new Map();
    for (const model of sceneModels) {
        const key = (Math.floor(model.sceneX / 1024) + 16) * 64 + Math.floor(model.sceneZ / 1024) + 16;
        if (!byChunk.has(key)) byChunk.set(key, []);
        byChunk.get(key).push(model);
    }

    endGroups?.();
    const meshSignatures = new Map();
    const modelSignatures = new Map();
    const layout = {slots: textureSlots};
    const previous = cache.chunksOf(squareId);
    const next = new Map();
    for (const [key, models] of byChunk) {
        yield;
        signal?.throwIfAborted();
        const endSignature = globalThis.sceneProbe?.span("chunkSignatures");
        const stored = previous?.get(key);
        const {signature, match} = chunkSignature(models, layout, stored, hashBuffer, meshSignatures, modelSignatures);
        endSignature?.();
        globalThis.sceneProbe?.count(!stored ? "chunk.miss" : match ? "chunk.match" : "chunk.reject");
        if (previous && !stored) globalThis.sceneProbe?.count("chunk.absent");
        let fragment = match ? stored.fragment : undefined;
        if (!fragment) {
            const output = {vertices: [], translucentVertices: [], animatedLocations: [], translucentLocations: [], sceneryRanges: []};
            const endFaces = globalThis.sceneProbe?.span("locFaces");
            yield* buildModels(models, addSceneModel, output, true);
            endFaces?.();
            const endFragment = globalThis.sceneProbe?.span("locBuffers");
            fragment = buildChunk(output);
            endFragment?.();
            globalThis.sceneProbe?.count("chunk.rebuilt");
        }
        const offsets = sceneBuffer.appendFragment(fragment, models.map(model => model.index));
        globalThis.sceneProbe?.count(match ? "chunk.reusedBytes" : "chunk.rebuiltBytes", fragment.byteLength);
        next.set(key, {signature, layout, fragment, ...offsets});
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

// TSPS builds the picker from SceneTileModel.faces and hiddenFaces for
// every full square, including transparent bridge and world-view decks.
export function buildTerrainPickData(scene, height, maxLevel = scene.planes.length - 1) {
    const size = MAP_SQUARE_SIZE;
    const tileOffsets = new Uint32Array(size * size + 1);
    const vertices = [], planes = [];
    const flags = scene.planes[1]?.renderFlags;
    function addTile(x, z, tile, drawPlane, heightPlane, includeHidden = true) {
        const {present, floorIds, colors, overlays, floorTextures} = scene.planes[heightPlane];
        const overlay = overlays?.[tile], underColor = colors?.[tile], underTexture = floorTextures?.[tile];
        if (present?.[tile] === 0 || !(floorIds?.[tile] || overlay || underColor != null || underTexture != null)) return;
        const [color, texture, shape, rotation] = overlay ?? [null, null, -1, 0];
        const sw = height(x, z, heightPlane), se = height(x + 1, z, heightPlane);
        const nw = height(x, z + 1, heightPlane), ne = height(x + 1, z + 1, heightPlane);
        for (const face of TILE_FACES[shape + 1][rotation]) {
            if (!includeHidden && (face.overlay ? color == null && texture == null :
                underColor == null && underTexture == null)) continue;
            for (const [index, [u, v]] of face.corners.entries()) {
                const [s, t] = face.samples[index];
                const y = (sw * (1 - s) + se * s) * (1 - t) + (nw * (1 - s) + ne * s) * t;
                vertices.push(x + u - 32, y - 1.5, z + v - 32);
            }
            planes.push(drawPlane << 2 | heightPlane);
        }
    }

    for (let z = 0; z < size; z++) {
        for (let x = 0; x < size; x++) {
            tileOffsets[z * size + x] = planes.length;
            const tile = x * size + z;
            const bridge = Number(!!(flags?.[tile] & TILE_FLAG_BRIDGE));
            const forcedGround = !!(flags?.[tile] & 8);
            const baseFlags = scene.planes[0].renderFlags?.[tile];
            if (forcedGround && scene.planes[1 + bridge]) {
                // The forced-ground copy includes only the faces TSPS draws.
                addTile(x, z, tile, 0, 1 + bridge, false);
            }
            for (let level = 0; level + bridge < scene.planes.length; level++) {
                const levelFlags = scene.planes[level].renderFlags?.[tile];
                const minLevel = levelFlags & 8 ? 0 : Math.max(0, level - bridge);
                if (!(baseFlags & 2) && (((levelFlags & 0x10) && level > maxLevel) || maxLevel < minLevel)) continue;
                if (level === 1 && forcedGround) continue;
                addTile(x, z, tile, level, level + bridge);
                if (level === 0 && bridge) addTile(x, z, tile, 0, 0);
            }
        }
    }
    tileOffsets[size * size] = planes.length;
    return {terrainPickTileOffsets: tileOffsets, terrainPickVertices: Float32Array.from(vertices),
        terrainPickPlanes: Uint8Array.from(planes)};
}

export class SdMapDataLoader {
    sceneChunkCache = new SceneChunkCache();
    modelHashBuf = new ModelHashBuffer();

    buildGeometry(input, signal, transparentTextures, sharedScene) {
        return finishBuild(this.buildGeometrySteps(input, signal, transparentTextures, sharedScene));
    }

    *buildGeometrySteps({scene, level, layers, heights, scrollingLayers, locUpdate, instance, worldEntity, farOnly, minimizeDrawCalls, allPlanes, roofCutawayGeometry}, signal, transparentTextures, sharedScene) {
        const height = heightSampler(scene, level, heights, sharedScene);
        if (sharedScene) {
            sharedScene.walls = wallOffsets(scene, level);
            sharedScene.models = new LocModelLoader();
        }
        const result = buildTileLocData(scene);
        if (instance) {
            result.instanceLocs = new Map();
            for (const plane of scene.planes) {
                for (const [id, x, z, shape, rotation, , , , , render] of plane.locPlacements ?? []) {
                    if (!render) continue;
                    result.instanceLocs.set(`${x},${z},${render.logicalLevel},${id},${shape | rotation << 6}`, render);
                }
            }
        }
        if (!farOnly && locUpdate !== "door") result.objSurfaceHeights = collectObjSurfaceHeights(scene);
        const packByChunk = !farOnly && !instance && locUpdate !== "door"
            ? (buffer, models, addModel, buildModels, buildChunk) => addSceneModelsByChunk(this.modelHashBuf, buffer, models, addModel, layers,
                this.sceneChunkCache, getMapSquareId(...scene.square), signal, minimizeDrawCalls, buildModels, roofCutawayGeometry, allPlanes, transparentTextures, buildChunk, scrollingLayers)
            : undefined;
        if (locUpdate !== "door") {
            Object.assign(result, yield* makeGeometrySteps(scene, level, layers, height, null, transparentTextures,
                {includeTerrain: !locUpdate, farOnly, sharedScene, locGroup: "loc", allPlanes, packByChunk, addSceneModels, appendFarSceneModels, scrollingLayers, minimizeDrawCalls, modelHashBuf: this.modelHashBuf, roofCutawayGeometry, instance, worldEntity}));
            if (!locUpdate) {
                const endIndex = globalThis.sceneProbe?.span("terrainIndex");
                result.terrainBounds = geometryBounds(result.floor);
                result.terrainScrollBounds = scrollingGeometryBounds(result.floor, scrollingLayers);
                indexTerrain(result, scene);
                endIndex?.();
                if (farOnly) {
                    if (sharedScene) sharedScene.models = undefined;
                    return compactFarMap(result);
                }
                const endPick = globalThis.sceneProbe?.span("terrainPick");
                const maxPickLevel = allPlanes || worldEntity ? scene.planes.length - 1 : level;
                Object.assign(result, buildTerrainPickData(scene, height, maxPickLevel));
                endPick?.();
            }
        }
        if (locUpdate !== "loc") {
            const endDoors = globalThis.sceneProbe?.span("doorPack");
            result.doors = yield* makeGeometrySteps(scene, level, layers, height, null, transparentTextures,
                {includeTerrain: false, sharedScene, locGroup: "door", allPlanes, addSceneModels, appendFarSceneModels, scrollingLayers, minimizeDrawCalls, modelHashBuf: this.modelHashBuf, roofCutawayGeometry, instance});
            endDoors?.();
        }
        if (sharedScene) sharedScene.models = undefined;
        return result;
    }

    // Ordinary inputs already contain the selected variants and placement spans.
    // Build model-local frames once per group, before applying any ground offsets.
    async sceneryAnimations(state, {scene, level, layers, heights, scrollingLayers, residentAnimations}, locations, signal, sharedScene) {
        const builder = state.sceneBuilder;
        if (!builder?.locTypeLoader) return [];
        await builder.locTypeLoader.init(signal);
        const height = heightSampler(scene, level, heights, sharedScene);
        const placements = scene.planes[level].locations;
        const {wallDisplacements, diagonalWalls} = sharedScene?.walls ?? wallOffsets(scene, level);
        const groups = new Map(), tracks = [];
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
            const [id, tx, tz, shape, angle, models, parent = id, plane = level, override] = placements[range.index];
            const type = builder.locTypeLoader.load(id);
            const modelType = shape === 11 ? 10 : shape >= 5 && shape <= 8 ? 4 : shape;
            const ids = type?.models?.[modelType];
            if (!ids?.length || ids.length !== models.length || models.some((m, i) => m !== ids[i])) continue;
            const placed = scene.types[parent];
            const source = scenerySequence(parent, shape, scene.types[id], placed, override);
            if (source.seqId < 0) continue;
            const [width, length] = angle & 1 ? [placed.length, placed.width] : [placed.width, placed.length];
            const x = tx + width / 2, z = tz + length / 2;
            const groundPlane = builder.locTypeLoader.load(parent)?.contourGroundType > 0 ? plane : undefined;
            const h = groundPlane !== undefined ? 0 : centerHeight(x, z, (u, v) => height(u, v, plane));
            const tile = (plane * 64 + tx) * 64 + tz;
            const [dx, dz] = decorationOffset(shape, angle, wallDisplacements.get(tile), diagonalWalls.get(tile));
            // Interaction uses the wall anchor before the render-only seam nudge.
            const [pickX, pickZ] = wallDecorationOffset(shape, angle, wallDisplacements.get(tile) ?? 16);
            const bridge = scene.planes[1]?.renderFlags?.[tx * 64 + tz] & TILE_FLAG_BRIDGE;
            const preparedOrigin = source.prepared ? {tileX: tx, tileY: tz, shape, rotation: angle, locId: parent} : undefined;
            const orientations = shape === 11 ? [angle + 4] : sceneryOrientations(shape, angle);
            const parts = [];
            for (const [part, rotation] of orientations.entries()) {
                const entity = new LocEntity(parent, modelType, rotation, plane, tx, tz, source.seqId, source.seqRandomStart);
                const key = [parent, tx, tz, shape, angle, plane, source.seqId, override, part].join(",");
                const offset = [x + (part ? 0 : dx / 128), h, z + (part ? 0 : dz / 128)];
                const geometryKey = [key, id, groundPlane, ...offset, ...models].join(",");
                if (residentAnimations?.has(geometryKey)) {
                    parts.push({...range, key, geometryKey, resident: true});
                    continue;
                }
                const groupKey = animationGroupKey(type, entity);
                let group = groups.get(groupKey);
                if (!group) {
                    const buffer = new SceneBuffer(state.transparentTextures, layers);
                    const anim = await addLocAnimationFrames(buffer, builder.locModelLoader, entity, type, signal, false);
                    if (!anim || !buffer.indices.length) break;
                    const geometry = buffer.buildLocAnimationData(anim, scrollingLayers);
                    group = {geometry, skeletal: anim.skeletal, baseFrame: anim.baseFrame,
                        durations: anim.frameLengths.map(length => length * 20),
                        looping: anim.frameStep > 0, loopStart: anim.frameStep > 0 ? anim.frameLengths.length - anim.frameStep : 0};
                    groups.set(groupKey, group);
                }
                const loc = {id, x: x * 128 + (part ? 0 : pickX), y: z * 128 + (part ? 0 : pickZ),
                    level: Math.max(0, plane - Number(!!bridge)),
                    frame: 0, skeletal: group.skeletal, seqId: entity.seqId};
                parts.push({...range, ...group, key, geometryKey, locsAnimated: [loc], offset,
                    groundPlane, preparedOrigin, randomStart: entity.seqRandomStart,
                    usesScrollingTexture: group.geometry.usesScrollingTexture,
                    bounds: placedBounds(group.geometry.bounds, offset, groundPlane)});
            }
            // A partial corner must never hide the complete static fallback.
            if (parts.length === orientations.length) tracks.push(...parts);
        }
        return tracks;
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
            if (!input.ordinary) {
                await state.sceneBuilder.buildSquareTerrain(square, materials, signal);
                return square;
            }
            signal.throwIfAborted();
            const attempt = input.ordinary;
            attempt.endLifetime = globalThis.sceneProbe?.span("sharedLifetime");
            const end = globalThis.sceneProbe?.span("sharedBuild");
            const builder = state.sceneBuilder;
            const steps = builder.buildSceneSteps(square, materials, attempt.input, signal);
            const scene = attempt.scene = await new BuildSteps(signal).run(steps);
            delete square.workerLocs;
            delete square.workerShadows;
            attempt.selections = builder.projectSquareLocs(square, builder.corePlacements(scene), state.modelIndex);
            if (!scene.doorOnly) {
                attempt.border = await builder.buildLocBorders(square, attempt.input.sceneLocUpdates,
                    state.modelIndex, signal, scene);
            }
            signal.throwIfAborted();
            end?.();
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
export async function instanceTerrainSquares(scene, instance, signal, textureLoader, locUpdate, transparentTextures, floorMaterials) {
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
            square.collisionDatas = scene.collisionMaps?.map(map => {
                const flags = new Int32Array(4096).fill(CollisionFlag.OBJECT_ROUTE_BLOCKER);
                for (let y = 0; y < 64; y++) {
                    const sy = my * 64 + y - originY;
                    if (sy < 0 || sy >= map.sizeY) continue;
                    for (let x = 0; x < 64; x++) {
                        const sx = mx * 64 + x - originX;
                        if (map.isWithinBounds(sx, sy)) flags[x + y * 64] = map.getFlag(sx, sy);
                    }
                }
                return {sizeX: 64, sizeY: 64, flags};
            });
            squares.set(square.square.join(","), square);
            if (!locUpdate) Object.assign(square, await textureLoader.squareMaterials(textureIds));
        }
    }
    const sceneBuf = new SceneBuffer(transparentTextures);
    const renderLocs = getSceneLocs(scene);
    const resolvedModels = new Map();
    for (const [door, records] of [[false, scene.sceneModels], [true, scene.doorSceneModels]]) {
        for (const {placement, model, entity, interactId, sceneHeight} of records ?? []) {
            const models = resolvedModels.get(placement) ?? [];
            models.push({model, door, part: entity, interactId, sceneHeight});
            resolvedModels.set(placement, models);
        }
    }
    const sceneryTextures = new Map();
    const modelOrigin = (loc, render, part, localX, localZ) => {
        const displaced = part === loc.models[0];
        return [render.sceneX - (loc.x - localX) * 128 + (displaced ? render.dx : 0),
            render.sceneZ - (loc.y - localZ) * 128 + (displaced ? render.dz : 0)];
    };
    for (const loc of scene.locations ?? []) {
        signal?.throwIfAborted();
        const x = originX + loc.x, z = originY + loc.y;
        const key = [x >> 6, z >> 6].join(",");
        const square = squares.get(key);
        if (loc.added) square.hasTemplate = true;
        const plane = square.planes[loc.level];
        const render = renderLocs.get(loc);
        if (!render) continue;
        const localX = x & 63, localZ = z & 63;
        const parts = loc.models.map(part => [...modelOrigin(loc, render, part, localX, localZ), part.rotation]);
        (plane.locPlacements ??= []).push([loc.id, localX, localZ, loc.type, loc.rotation, [], undefined,
            render.width, render.length, {roofTile: [localX, localZ], logicalLevel: render.logicalLevel, planeCullLevel: render.planeCullLevel,
                groundY: -loc.centerHeight / 128 - 1.5, parts}]);
        const type = scene.locTypeLoader.load(loc.id);
        const door = !(loc.seqOverride >= 0) && isDoorLocType(type);
        const models = (resolvedModels.get(loc) ?? []).slice();
        if ((door && locUpdate !== "loc") || (!door && locUpdate !== "door")) {
            for (const part of loc.models) {
                let model = scene.staticModels.get(part.modelKey);
                if (model && !model.faceColors3) {
                    model = model.light(model.ambient, model.contrast, -50, -10, -50);
                }
                if (model) models.push({model, door, part, interactId: loc.id, sceneHeight: loc.centerHeight});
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
        if (!models.length) continue;
        const vertices = [], alpha = [];
        const tex = sceneryTextures.get(key) ?? new Set();
        sceneryTextures.set(key, tex);
        const doubleSided = isRoofLocModelType(loc.type);
        for (const {model, part, sceneHeight} of models) {
            const [offsetX, offsetZ] = modelOrigin(loc, render, part, x & 63, z & 63);
            sceneBuf.addModel(model, offsetX, sceneHeight, offsetZ, vertices, alpha, tex, doubleSided);
        }
        if (!vertices.length && !alpha.length) continue;
        const {interactId, door: doorGeometry} = models[0];
        const placement = {id: interactId, x, z, rotation: loc.rotation, sizeX: render.width, sizeY: render.length, shape: loc.type};
        const lowDetail = isLowDetailInstanceLoc(scene, loc, type.squareType(), floorMaterials);
        const sceneModel = {
            prepacked: true, modelKey: loc.id, level: loc.heightLevel, interactId,
            roofTile: [x & 63, z & 63], planeCullLevel: render.planeCullLevel,
            priority: render.priority, lowDetail, doubleSided,
            chunk: modelOrigin(loc, render, models[0].part, localX, localZ)
                .map(coordinate => Math.floor(coordinate / 1024) * 8),
        };
        (plane.staticLocs ??= []).push({...placement, sceneModel, door: doorGeometry, textureIds: true,
            vertices: Float32Array.from(vertices), alpha: Float32Array.from(alpha)});
    }
    const addAnimation = ({placement, part, entity, interactId, preparedOrigin, geometryKey}, anim, packed) => {
        const render = renderLocs.get(placement);
        if (!render) return;
        const x = originX + placement.x, z = originY + placement.y;
        const square = squares.get([x >> 6, z >> 6].join(","));
        const roofTile = [x & 63, z & 63];
        const {planeCullLevel, width, length} = render;
        const roof = {roofTile, planeCullLevel, width, length, shape: placement.type};
        const group = square.locAnimations ??= [];
        const [offsetX, offsetZ] = modelOrigin(placement, render, part, ...roofTile);
        const offset = [offsetX / 128 - 32, -placement.centerHeight / 128 - 1.5, offsetZ / 128 - 32];
        if (!anim) {
            group.push({geometryKey, resident: true, ...roof, offset,
                entityPosition: {level: render.logicalLevel, x: offsetX, y: offsetZ}});
            return;
        }
        const locAnimated = {id: interactId, level: render.logicalLevel, seqId: entity.seqId, frame: 0,
            skeletal: anim.skeletal, x: offsetX, y: offsetZ};
        const prepared = preparedOrigin && {tileX: roofTile[0], tileY: roofTile[1],
            shape: placement.type, rotation: placement.rotation, locId: placement.id};
        if (packed.textureIds.size) {
            const key = square.square.join(",");
            const ids = sceneryTextures.get(key) ?? new Set();
            for (const id of packed.textureIds) ids.add(id);
            sceneryTextures.set(key, ids);
        }
        group.push({packed, geometryKey, level: placement.level, id: entity.id, locsAnimated: [locAnimated],
            ...roof, preparedOrigin: prepared, sourceFrames: anim.sourceFrames,
            packetSlot: placement.seqOverride === undefined ? undefined
                : [x, z, placement.collisionLevel, placement.type, placement.rotation].join(","),
            key: [x,z,placement.level,entity.id,entity.type,entity.rotation,entity.seqId].join(","),
            offset,
            randomStart: entity.seqRandomStart});
    };
    for (const loc of scene.residentLocAnimations ?? []) addAnimation(loc);
    for (const {anim, locs} of scene.locAnimatedGroups ?? []) {
        const packed = sceneBuf.packLocFrames(scene.locAnimationGeometry, anim);
        if (packed) for (const loc of locs) addAnimation(loc, anim, packed);
    }
    for (const [key, ids] of sceneryTextures) {
        if (!ids.size) continue;
        const square = squares.get(key);
        const materials = await textureLoader.squareMaterials(ids);
        Object.assign(square.textures, materials.textures);
        Object.assign(square.textureScrolls, materials.textureScrolls);
    }
    return squares;
}
