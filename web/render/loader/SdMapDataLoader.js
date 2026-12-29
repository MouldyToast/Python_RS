import { fitFloorDecoration } from "../loc/FloorDecorationFit.js";
import { compactFarMap } from "./FarMapData.js";
import { getPaletteBrightness } from "../../rs/util/ColorUtil.js";
import { CollisionFlag } from "../../common/CollisionFlag.js";
import { simplifyFarModel } from "./FarScene.js";
import gameCache from "../../game-cache.json" with { type: "json" };
import { collectObjSurfaceHeights, createObjSurfaceHeights, isObjSurface, setObjSurfaceHeight } from "../../rs/scene/ObjSurfaceHeights.js";
import { VarManager } from "../../rs/config/vartype/VarManager.js";
import { EXCLUDED_SEQUENCES } from "../../game/plugins/animationsmoothing/exclusions.js";
import { ModelHashBuffer, getModelHash, getModelSignature } from "../buffer/ModelHashBuffer.js";
import { CHUNK_SIGNATURE_HEADER, CHUNK_SIGNATURE_WORDS, SceneChunkCache } from "./SceneChunkCache.js";
import { VertexBuffer } from "../buffer/VertexBuffer.js";
import { ContourGroundType, SceneBuffer, createModelInfoTextureData, geometryBounds, indexTerrain, countModelFaces } from "../buffer/SceneBuffer.js";
import { BuildSteps, finishBuild } from "../../common/utils/BuildSteps.js";
import { resolveScenery, squareHeight } from "../../scene_geometry.js";
import { embeddedWallDecorationShift, wallDecorationNudge, wallDecorationOffset } from "../../rs/scene/WallDecorationOffset.js";
import { NULL_DRAW_RANGE } from "../DrawRange.js";
import { locPriority, isRoofLocModelType, isDoorLocType, isLowDetail, getLocPlaneCullLevel, getSceneLocs, isLowDetailInstanceLoc, markRoofGeometry } from "../loc/SceneLocs.js";
import { recordVarReads } from "../../game/worker/MapSquareCache.js";
import { LocEntity } from "../../rs/scene/entity/LocEntity.js";
import { preparedLocSequence, scenerySequence } from "../../rs/scene/LocPacketAnimation.js";
import { minimapBridgeOffset } from "../../rs/map/MinimapImageRenderer.js";
import { getMapSquareId } from "../../rs/map/MapFileIndex.js";
import { npcOwnerMapId } from "../npc/NpcRenderTemplate.js";
import { SceneBuilder, sceneryOrientations } from "../../rs/scene/SceneBuilder.js";
import { Scene } from "../../rs/scene/Scene.js";
import { TILE_FACES } from "../../rs/scene/SceneTileModel.js";
import {
    HEIGHT_MAP_LAYERS, MAX_LEVELS, TILE_SURFACE_NONE, getTileSurfaceKind,
} from "../../game/scene/TileSurface.js";

import { TILE_FLAG_BRIDGE, tileDrawPlane } from "../../game/scene/TileRenderFlags.js";

const MAP_SQUARE_SIZE = 64;
const UNITS_TILE_HEIGHT_BASIS = 8;

function extractMinimapIcons({planes, size = MAP_SQUARE_SIZE}, border, locTypes, elements, vars) {
    const floors = planes.map(() => new Map());
    for (const [level, plane] of planes.entries()) {
        for (const [id, x, y, type] of plane?.minimapLocs ?? plane?.locPlacements ?? []) {
            if (type !== 22 || x < border || y < border || x >= size - border || y >= size - border) continue;
            const tile = x * size + y;
            // Landmarks use the shifted decoration slot only, never the linked copy.
            floors[level - minimapBridgeOffset(planes, tile)]?.set(tile, id);
        }
    }
    return floors.map(decorations => {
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
    });
}

export async function loadMinimapData(state, input, terrainMissing, signal, sharedScene) {
    const {level, instance, minimapVars, locUpdate} = input;
    const locTypes = state.sceneBuilder.locTypeLoader;
    await Promise.all([locTypes.init(signal), state.mapElementTypeLoader.init(signal)]);
    const {scene, border} = await loadMinimapScene(state, input, signal, sharedScene);
    const vars = VarManager.fromSceneryVars(minimapVars ?? {});
    const endIcons = globalThis.sceneProbe?.span("icons");
    const floors = instance || locUpdate || input.reuseMinimapTerrain
        ? scene.planes.map((_, i) => i) : terrainMissing ? [level] : [];
    const {result, reads} = recordVarReads(vars, tracked => {
        const minimapIcons = extractMinimapIcons(scene, border, locTypes, state.mapElementTypeLoader, tracked);
        endIcons?.();
        if (!floors.length) return {minimapIcons};
        const minimapLayers = [];
        for (const plane of floors) {
            minimapLayers[plane] = state.minimapImageRenderer.renderScenery(scene, plane, input.neighbors, border, tracked);
        }
        return {minimapIcons, minimapLayers};
    });
    result.reads = reads;
    if (terrainMissing && !locUpdate && !input.reuseMinimapTerrain) {
        result.minimapTerrain = [];
        result.minimapPalette = [];
        for (const plane of floors) {
            result.minimapPalette[plane] = getPaletteBrightness();
            result.minimapTerrain[plane] = await state.minimapImageRenderer.renderTerrain(scene, plane, border);
        }
    }
    return result;
}

async function loadMinimapScene(state, {scene, sceneLocUpdates, locUpdate}, signal, sharedScene) {
    if (sharedScene) {
        const end = globalThis.sceneProbe?.span("minimapScene");
        const view = await minimapScene(state, sharedScene, locUpdate);
        globalThis.sceneProbe?.count("minimap.shared");
        end?.();
        return {scene: view, border: Scene.MAP_SQUARE_BORDER_SIZE};
    }
    if (!sceneLocUpdates) return {scene, border: 0};
    const materials = await state.floorMaterialsLoader.get(0);
    const bordered = await state.sceneBuilder.buildMinimapScene(...scene.square, materials, sceneLocUpdates, signal);
    return {scene: await minimapScene(state, bordered), border: Scene.MAP_SQUARE_BORDER_SIZE};
}

export async function loadMinimap(state, input, signal) {
    const {scene, border} = await loadMinimapScene(state, input, signal);
    const vars = VarManager.fromSceneryVars(input.minimapVars ?? {});
    const layer = state.minimapImageRenderer.renderScenery(scene, input.level, input.neighbors, border, vars);
    const brightness = getPaletteBrightness();
    const terrain = await state.minimapImageRenderer.renderTerrain(scene, input.level, border);
    return {terrain, brightness, layer};
}

// Keep the original planes just like compact squares. Both minimap passes
// resolve the column at the point of use. Instance edits replace raw loc lists.
async function minimapScene(state, scene, placementsOnly) {
    const size = scene.sizeX;
    const planes = scene.tileRenderFlags.map(() => ({colors: [], overlays: {}, underlayCorners: [], renderFlags: {}, locPlacements: []}));
    const materials = placementsOnly && !scene.tileModels && await state.floorMaterialsLoader?.get(0);
    for (const [level, flags] of scene.tileRenderFlags.entries()) {
        const plane = planes[level];
        const writeModel = (index, model) => {
            if (model.underlay) plane.colors[index] = model.underlay[0];
            if (model.overlay) plane.overlays[index] = [...model.overlay, model.shape, model.rotation, model.secondary];
        };
        for (let x = 0; x < size; x++) {
            for (let y = 0; y < size; y++) {
                if (!flags[x][y]) continue;
                const index = x * size + y;
                plane.renderFlags[index] = flags[x][y];
                // A placement-only edit needs just the deck's base, even when
                // the door or instance build skipped tile models and blending.
                if (placementsOnly && level === 1 && (flags[x][y] & TILE_FLAG_BRIDGE) &&
                    x > 0 && y > 0 && x < size - 1 && y < size - 1) {
                    const model = materials ? SceneBuilder.tileModelAt(scene, materials, level, x, y)
                        : scene.tileModels?.[level].tiles.get(index);
                    if (model) writeModel(index, model);
                }
            }
        }
        if (placementsOnly) continue;
        const {tiles, blended} = scene.tileModels[level];
        for (const [index, model] of tiles) {
            writeModel(index, model);
            if (!model.underlay) continue;
            const x = Math.floor(index / size), y = index % size;
            const hsl = blended[x][y];
            if (hsl >= 0) plane.underlayCorners[index + x] = hsl;
        }
    }
    for (const {id, x, y, level, type, rotation} of scene.locations) {
        planes[level].locPlacements.push([id, x, y, type, rotation]);
    }
    return {size, planes};
}

export async function loadInstanceMinimapData(state, scene, input) {
    const {regionX, regionY} = input.instance;
    const source = await minimapScene(state, scene, input.locUpdate);
    return {size: scene.sizeX, x: (regionX - 6) * 8, z: (regionY - 6) * 8, source,
        ...await loadMinimapData(state, {scene: source, instance: true, locUpdate: input.locUpdate,
            reuseMinimapTerrain: input.reuseMinimapTerrain, minimapVars: input.sceneryVars}, true)};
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
    if (scene.size && scene.size !== MAP_SQUARE_SIZE) {
        const size = scene.size, cells = size * size;
        const data = new Int16Array(HEIGHT_MAP_LAYERS * cells);
        for (let level = 0; level < MAX_LEVELS; level++) {
            const heights = scene.planes[level].heights;
            for (let x = 0; x < size; x++) for (let z = 0; z < size; z++) {
                const tile = x * size + z, index = z * size + x;
                data[level * cells + index] = heights[tile] / UNITS_TILE_HEIGHT_BASIS;
                data[(MAX_LEVELS + level) * cells + index] = tileSurfaceKind(scene, level, tile);
            }
        }
        return data;
    }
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

async function addLocAnimationFrames(sceneBuf, loader, entity, type, signal, smooth, contour) {
    const sequence = await loader.seqTypeLoader.get(entity.seqId);
    if (!sequence) return;
    const skeletal = sequence.skeletalId >= 0;
    const count = skeletal ? sequence.skeletalDuration : sequence.frameIds?.length;
    if (!count) return;
    // Instance tracks use Float32 source corners. Ordinary SD scenery
    // stores whole cache units in packed vertex words.
    const fractional = !sceneBuf.vertexBuf;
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
                contour, {blend: cycle / length, nextFrame: next, fractional});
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
        const rest = await loader.getModelAnimated(type, entity.type, entity.rotation, -1, 0, contour);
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

export async function addLocEntities(scene, builder, vars = {}, signal, transparentTextures = new Set(), smooth = false, {locUpdate, residentAnimations, selected, farOnly} = {}) {
    const loader = builder.locTypeLoader;
    const varManager = VarManager.fromSceneryVars(vars);
    scene.sceneModels = [];
    scene.doorSceneModels = [];
    const sceneBuf = new SceneBuffer(transparentTextures);
    const resolved = [];
    const groups = new Map();
    scene.residentLocAnimations = [];
    for (const placement of scene.locations) {
        const shown = selected?.get(placement);
        if (selected && !shown) continue;
        for (const entity of placement.models) {
            if (!(entity instanceof LocEntity)) continue;
            signal?.throwIfAborted();
            const parent = loader.load(entity.id);
            let type = parent;
            let animatedEntity = entity;
            if (parent.transforms) {
                type = shown ? loader.load(shown[0]) : parent.transform(varManager, loader);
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
            const isDoor = isDoorLocType(type);
            if ((locUpdate === "door" && !isDoor) || (locUpdate === "loc" && isDoor)) continue;
            const needsRestModel = !!selected || isDoor || animatedEntity.seqId === -1;
            const weighted = type.contourGroundType === 2;
            let contour;
            if ((needsRestModel || weighted) && type.models?.[entity.type]?.length) {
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
                contour = {heightMap: heights, heightMapAbove: scene.tileHeights[entity.level + 1],
                    entityX: (x << 7) + (width << 6), entityY: sceneHeight, entityZ: (y << 7) + (length << 6)};
            }
            if (needsRestModel && contour) {
                const model = await builder.locModelLoader.getModelAnimated(type, entity.type, entity.rotation,
                    -1, -1, contour);
                if (!model) scene.missingModel = true;
                if (model) {
                    const target = isDoor ? scene.doorSceneModels : scene.sceneModels;
                    const sequence = {seqId: animatedEntity.seqId, seqRandomStart: animatedEntity.seqRandomStart,
                        prepared: prepared !== undefined};
                    target.push({entity, placement, model, sequence, interactId: type.id, sceneHeight: contour.entityY,
                        groundConforming: type.contourGroundType > 0, forceMerge: type.contourGroundType > 1});
                }
            }
            const loc = {placement, part: entity, entity: animatedEntity, interactId: type.id, preparedOrigin: prepared === undefined
                ? undefined : {tileX: entity.tileX, tileY: entity.tileY, shape: entity.type}};
            resolved.push(loc);
            // Ordinary tracks are keyed by the installed placement index. Group
            // their frames before packing, then attach the writer's final spans.
            if (selected || farOnly) continue;
            if (!isDoor && animatedEntity.seqId !== -1 && type.models?.[entity.type]?.length) {
                if (weighted) loc.contour = {plane: entity.level, entityY: contour.entityY};
                const poseKey = animationGroupKey(type, animatedEntity);
                loc.geometryKey = [placement.x, placement.y, placement.level, entity.id, poseKey].join(",");
                const key = weighted ? loc.geometryKey : poseKey;
                if (residentAnimations?.has(loc.geometryKey)) {
                    scene.residentLocAnimations.push(loc);
                    continue;
                }
                let group = groups.get(key);
                if (!group) {
                    const anim = await addLocAnimationFrames(sceneBuf, builder.locModelLoader, animatedEntity, type, signal, smooth, contour);
                    if (!anim) continue;
                    group = {anim, locs: []};
                    groups.set(key, group);
                }
                group.locs.push(loc);
            }
        }
    }
    scene.locAnimationGeometry = {indices: new Uint32Array(sceneBuf.indices.slice().buffer), models: sceneBuf.models};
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
    const span = scene.size ?? MAP_SQUARE_SIZE;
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

// The padded grid stores signed cache heights. Match the surface texture
// and keep the existing clamped fallback outside the six-tile border.
function heightSampler(scene, level, heights, sharedScene) {
    if (scene.size && scene.size !== MAP_SQUARE_SIZE) {
        const at = v => Math.min(scene.size - 1, Math.max(0, Math.floor(v)));
        return (u, v, plane = level) => scene.planes[plane].heights[at(u) * scene.size + at(v)] / 128;
    }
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

function decorationTile(scene, level, x, z, height) {
    const plane = scene.planes[level], i = x * (scene.size ?? MAP_SQUARE_SIZE) + z;
    if (plane.present?.[i] === 0) return;
    const [color, texture, shape = -1, rotation = 0] = plane.overlays?.[i] ?? [];
    const y = (u, v) => -128 * height(u, v, level);
    return {underlay: plane.colors?.[i] != null || plane.floorTextures?.[i] != null,
        overlay: color != null || texture != null, shape, rotation,
        corners: [y(x, z), y(x + 1, z), y(x + 1, z + 1), y(x, z + 1)]};
}

export function makeGeometry(...args) {
    return finishBuild(makeGeometrySteps(...args));
}

export function* makeGeometrySteps(scene, level, layers, height, onlyPlacement = null, transparentTextures,
    {includeTerrain = true, farOnly = false, sharedScene, locGroup = "all", allPlanes = false, chunkCache, signal, scrollingLayers, minimizeDrawCalls = false, modelHashBuf = new ModelHashBuffer(), roofCutawayGeometry = false, instance = false, worldEntity = false, hdMaterials = false, overrideRenderPos} = {}) {
    const { locations } = scene.planes[level];
    const buffer = new SceneBuffer(transparentTextures, layers, scrollingLayers, allPlanes);
    buffer.roofCutawayGeometry = roofCutawayGeometry;
    const vertices = [];
    const roofLocPlanes = roofCutawayGeometry ? new Uint8Array((scene.size ?? MAP_SQUARE_SIZE) ** 2) : undefined;
    const drawRanges = [];
    if (onlyPlacement === null && includeTerrain) {
        const endPack = globalThis.sceneProbe?.span("terrainPack");
        // TSPS only adds gap geometry for HD. Hidden faces still participate in terrain picking.
        const fillTerrainGaps = hdMaterials && !worldEntity && !overrideRenderPos;
        const terrainLighting = sharedScene ? (sharedScene.terrainLighting ??= []) : [];
        const terrainLevels = allPlanes ? scene.planes.map((_, index) => index) : [level];
        for (const terrainLevel of terrainLevels) {
            drawRanges.push(...yield* buffer.addTerrainSteps(scene, terrainLevel, layers, height, vertices,
                terrainLighting, roofCutawayGeometry, allPlanes, level, fillTerrainGaps, sharedScene));
        }
        endPack?.();
    }
    const floor = includeTerrain ? Float32Array.from(vertices) : undefined;
    if (floor) vertices.length = 0;
    const staticLocRanges = [];
    const staticModels = [];
    if (onlyPlacement === null) {
        const staticLocs = instance ? scene.planes.flatMap(plane => plane.staticLocs ?? []) : scene.planes[level].staticLocs ?? [];
        if (roofLocPlanes && locGroup !== "door") {
            for (const {shape, width, length, ...anchor} of scene.animatedRoofLocs ?? []) {
                markRoofGeometry(roofLocPlanes, anchor, shape, width, length);
            }
        }
        // Prepacked instance spans occupy the start of the native selector space.
        for (const {vertices, alpha, door, textureIds = door, sceneModel, ...placement} of staticLocs) {
            if (locGroup !== "all" && !!door !== (locGroup === "door")) continue;
            staticLocRanges.push({...placement, first: buffer.opaqueLength / 9, count: vertices.length / 9});
            const sm = {...sceneModel, vertices, alpha, textureIds, prepacked: true,
                opaqueStart: buffer.opaqueLength, alphaStart: buffer.alphaLength,
                roofTile: roofCutawayGeometry && sceneModel.planeCullLevel > 0 ? sceneModel.roofTile : undefined};
            if (roofLocPlanes && (vertices.length || alpha?.length)) {
                markRoofGeometry(roofLocPlanes, sm, placement.shape, placement.sizeX, placement.sizeY);
            }
            buffer.opaqueLength += vertices.length;
            buffer.alphaLength += alpha?.length ?? 0;
            staticModels.push(sm);
        }
    }
    const belongsToGroup = ([id]) => locGroup === "all" || isDoorLocType(scene.types[id]) === (locGroup === "door");
    const renderModels = sharedScene?.renderModels ?? (locations.length
        ? SceneBuilder.buildProjectedScene(scene, level, height, onlyPlacement, allPlanes) : new Map());
    const {wallDisplacements, diagonalWalls} = sharedScene?.walls ?? wallOffsets(scene, level);

    function* sceneModels() {
        for (const [index, placement] of locations.entries()) {
            if (onlyPlacement !== null ? index !== onlyPlacement : !belongsToGroup(placement)) continue;
            const record = renderModels.get(placement);
            if (!record?.parts.length) continue;
            const [id, x, z, shape, angle, , parent = id, mapLevel = level, override] = placement;
            const type = scene.types[id], base = scene.types[parent] ?? type;
            const {render} = record;
            const tile = (mapLevel * 64 + x) * 64 + z;
            const [dx, dz] = render ? [render.dx, render.dz] :
                decorationOffset(shape, angle, wallDisplacements.get(tile), diagonalWalls.get(tile));
            const width = render?.width ?? (shape === 10 || shape === 11 ? (angle & 1 ? base.length : base.width) : 1);
            const length = render?.length ?? (shape === 10 || shape === 11 ? (angle & 1 ? base.width : base.length) : 1);
            const cx = render ? render.sceneX - SCENE_BORDER_SIZE * 128 : x * 128 + width * 64;
            const cz = render ? render.sceneZ - SCENE_BORDER_SIZE * 128 : z * 128 + length * 64;
            const animated = !isDoorLocType(type) && (sharedScene ? record.sequence?.seqId :
                scenerySequence(parent, shape, type, base, override).seqId) >= 0;
            const lowDetail = isLowDetail(scene.planes[mapLevel], x, z, type, shape);
            if (farOnly && (animated || lowDetail)) continue;
            const planeCullLevel = render?.planeCullLevel ?? getLocPlaneCullLevel(scene, mapLevel, x, z, shape);
            const roofTile = roofLocPlanes && planeCullLevel > 0 ? [x, z] : undefined;
            if (roofTile) markRoofGeometry(roofLocPlanes, {roofTile, planeCullLevel}, shape,
                shape === 10 || shape === 11 ? width : 1, shape === 10 || shape === 11 ? length : 1);
            for (const [i, {model: source, sceneHeight}] of record.parts.entries()) {
                const sceneX = i ? cx : cx + dx, sceneZ = i ? cz : cz + dz;
                const model = shape === 22 && !animated
                    ? fitFloorDecoration(source, sceneX - x * 128, sceneZ - z * 128, sceneHeight,
                        decorationTile(scene, mapLevel, x, z, height))
                    : source;
                yield {
                    model, sceneX, sceneZ, sceneHeight, heightOffset: 0, level: mapLevel, planeCullLevel, roofTile,
                    animated, placementIndex: index, partCount: record.parts.length, lowDetail,
                    chunk: [Math.floor(sceneX / 1024) * 8, Math.floor(sceneZ / 1024) * 8],
                    interactId: id, interactType: 1, priority: locPriority(shape),
                    doubleSided: isRoofLocModelType(shape), groundConforming: type.groundConforming,
                    forceMerge: model !== source || !!type.contourLimit || (type.groundConforming && !type.contourGround),
                    contourGround: type.contourGround ? ContourGroundType.VERTEX : ContourGroundType.CENTER_TILE,
                };
            }
        }
    }

    const heightBounds = new Map();
    function getHeightBounds(plane) {
        if (!heightBounds.has(plane)) {
            let min = Infinity, max = -Infinity;
            const size = scene.size ?? MAP_SQUARE_SIZE;
            const pad = size === MAP_SQUARE_SIZE ? SCENE_BORDER_SIZE : 0;
            for (let x = -pad; x <= size + pad; x++) {
                for (let z = -pad; z <= size + pad; z++) {
                    const y = height(x, z, plane) - 1.5;
                    min = Math.min(min, y);
                    max = Math.max(max, y);
                }
            }
            heightBounds.set(plane, [min, max]);
        }
        return heightBounds.get(plane);
    }

    const endGroups = globalThis.sceneProbe?.span("modelGroups");
    const models = [...sceneModels(), ...staticModels];
    endGroups?.();
    if (chunkCache) {
        yield* addSceneModelsByChunk(modelHashBuf, buffer, models, minimizeDrawCalls, chunkCache,
            getMapSquareId(...scene.square), getHeightBounds, signal);
    } else if (models.length) {
        yield* addSceneModels(modelHashBuf, buffer, models, minimizeDrawCalls, getHeightBounds, false, farOnly);
    }
    const endBuffers = globalThis.sceneProbe?.span("locFinalize");
    const packed = buildLocGeometryData(buffer);
    endBuffers?.();
    return {...packed, floor, drawRanges, staticLocRanges, roofLocPlanes};
}

export function buildLocGeometryData(sceneBuf) {
    const {vertexBuf, indices, sceneryCommands, opaque, alpha, animatedLocations, opaqueLength, bounds, scrollBounds} = sceneBuf;
    const nativeScenery = sceneryCommands.length ? {
        vertices: vertexBuf.words.slice(0, vertexBuf.count * 3),
        faceBias: vertexBuf.faceBias?.slice(0, vertexBuf.count),
        indices: new Uint32Array(indices.slice().buffer),
        modelTextureData: createModelInfoTextureData(sceneryCommands),
    } : undefined;
    return {nativeScenery, sceneryDrawRanges: opaque, sceneryDrawRangesAlpha: alpha, animatedLocations,
        opaqueEnd: opaqueLength, terrainEnd: 0, bounds, scrollBounds};
}

// A missing native sequence keeps a separately hideable rest pose. The
// selector uses placement order in nine-float units, independent of draw order.
function addRestPoses(buffer, models) {
    for (let i = 0; i < models.length;) {
        const sm = models[i];
        if (!sm.animated) {
            if (!sm.prepacked) {
                buffer.opaqueLength += sm.opaqueCount;
                buffer.alphaLength += sm.translucentCount;
            }
            i++;
        } else {
            const parts = models.slice(i, i + sm.partCount);
            const opaque = {start: buffer.opaqueLength}, alpha = {start: buffer.alphaLength};
            buffer.addModelGroup({models: parts, transparent: false}, opaque);
            buffer.addModelGroup({models: parts, transparent: true}, alpha);
            if (buffer.chunkLocal || opaque.count || alpha.count) {
                const loc = {index: buffer.chunkLocal ? i : sm.placementIndex, opaqueStart: opaque.start, opaqueCount: opaque.count,
                    translucentStart: alpha.start, translucentCount: alpha.count, ...roofRangeModel(sm, buffer.allPlanes)};
                if (buffer.chunkLocal) loc.partCount = sm.partCount;
                buffer.animatedLocations.push(loc);
            }
            buffer.opaqueLength += opaque.count;
            buffer.alphaLength += alpha.count;
            i += sm.partCount;
        }
    }
}

const MERGE_INSTANCED_FACES = 3000;

function roofRangeModel(model, allPlanes) {
    return model && (allPlanes || model.roofTile) ? {roofTile: model.roofTile, planeCullLevel: model.planeCullLevel} : undefined;
}

function groupByLevelAndPlane(models, splitRoofTiles = false) {
    const groups = new Map();
    for (const sm of models) {
        const plane = sm.planeCullLevel ?? sm.level;
        const tile = splitRoofTiles && plane > 0 ? ":" + sm.roofTile.join(":") : "";
        const key = `${sm.level}:${plane}${tile}`;
        const group = groups.get(key);
        if (group) group.push(sm);
        else groups.set(key, [sm]);
    }
    return groups;
}

function onlySingleCopyGroups(models) {
    for (const group of groupByLevelAndPlane(models).values()) if (group.length > 1) return false;
    return true;
}

function createModelGroups(groups, models, transparent) {
    for (const sm of models) {
        const plane = sm.planeCullLevel ?? sm.level;
        const bits = Number(transparent) | (Number(sm.lowDetail) << 1) | (sm.level << 2) |
            (sm.priority << 4) | (plane << 7);
        const tile = sm.roofTile ? ":" + sm.roofTile.join(":") : "";
        const key = `${bits}:${sm.chunk[0]}:${sm.chunk[1]}${tile}`;
        const group = groups.get(key);
        if (group) group.models.push(sm);
        else groups.set(key, {transparent, models: [sm]});
    }
}

export function* addSceneModels(hashBuffer, sceneBuf, sceneModels, minimizeDrawCalls, getHeightBounds, far = false, farOnly = false) {
    const {roofCutawayGeometry} = sceneBuf;
    if (farOnly) {
        yield* appendFarSceneModels(hashBuffer, sceneBuf, sceneModels, roofCutawayGeometry);
        return;
    }
    const groupedModels = new Map(), modelGroupMap = new Map();
    const textures = sceneBuf.transparentTextures;
    const endHash = globalThis.sceneProbe?.span("locFaces");
    for (const sm of sceneModels) {
        if (sm.animated) continue;
        if (sm.prepacked) {
            if (sm.vertices.length) createModelGroups(modelGroupMap, [sm], false);
            if (sm.alpha?.length) createModelGroups(modelGroupMap, [sm], true);
            continue;
        }
        const key = `${getModelHash(hashBuffer, sm.model)}:${Number(sm.doubleSided)}:${sm.chunk[0]}:${sm.chunk[1]}`;
        const group = groupedModels.get(key);
        if (group) group.push(sm);
        else groupedModels.set(key, [sm]);
    }
    endHash?.();
    for (const models of groupedModels.values()) {
        yield;
        let endFaces = globalThis.sceneProbe?.span("locFaces");
        const first = models[0];
        const [opaqueCount, transparentCount] = countModelFaces(first.model, textures);
        const forced = [], instances = [];
        for (const sm of models) {
            (sm.forceMerge ? forced : instances).push(sm);
            // The native animation selector addresses the original placement
            // order in nine-float units, independently of the packed draw order.
            const stride = sm.doubleSided ? 54 : 27;
            sm.opaqueCount = stride * opaqueCount;
            sm.translucentCount = stride * transparentCount;
        }
        createModelGroups(modelGroupMap, forced, false);
        if (transparentCount) createModelGroups(modelGroupMap, forced, true);
        const n = instances.length;
        const single = n > 1 && onlySingleCopyGroups(instances);
        const singleOpaque = [], singleTransparent = [];
        for (const transparent of [false, true]) {
            const count = transparent ? transparentCount : opaqueCount;
            if (transparent && !count) continue;
            if (n === 1 || single || n * count < MERGE_INSTANCED_FACES || minimizeDrawCalls) {
                createModelGroups(modelGroupMap, instances, transparent);
                continue;
            }
            endFaces?.();
            const endWrite = globalThis.sceneProbe?.span("locBuffers");
            const offset = sceneBuf.indexByteOffset();
            const local = sceneBuf.addSharedModel(first, transparent);
            const elements = (sceneBuf.indexByteOffset() - offset) / 4;
            for (const group of groupByLevelAndPlane(instances, roofCutawayGeometry).values()) {
                if (group.length === 1 && (!roofCutawayGeometry || group[0].planeCullLevel === 0)) {
                    (transparent ? singleTransparent : singleOpaque).push(group[0]);
                } else {
                    sceneBuf.addInstances(group, transparent, offset, elements, local, getHeightBounds(group[0].level));
                }
            }
            endWrite?.();
            endFaces = globalThis.sceneProbe?.span("locFaces");
        }
        createModelGroups(modelGroupMap, singleOpaque, false);
        createModelGroups(modelGroupMap, singleTransparent, true);
        endFaces?.();
    }
    for (const group of modelGroupMap.values()) {
        yield;
        const end = globalThis.sceneProbe?.span("locBuffers");
        sceneBuf.addModelGroup(group);
        end?.();
    }
    if (!far) {
        const endRest = globalThis.sceneProbe?.span("locBuffers");
        addRestPoses(sceneBuf, sceneModels);
        endRest?.();
        yield* appendFarSceneModels(hashBuffer, sceneBuf, sceneModels, roofCutawayGeometry);
    }
}

function* appendFarSceneModels(hashBuffer, buffer, models, roofCutawayGeometry) {
    const endFaces = globalThis.sceneProbe?.span("locFaces");
    const simplified = new Map();
    const farModels = [];
    for (const sm of models) {
        if (sm.animated || sm.lowDetail) continue;
        if (sm.prepacked || sm.groundConforming || sm.priority === 3 || sm.contourGround === ContourGroundType.VERTEX) {
            farModels.push({...sm, forceMerge: true});
            continue;
        }
        let model = simplified.get(sm.model);
        if (!model) {
            model = simplifyFarModel(sm.model);
            simplified.set(sm.model, model);
        }
        farModels.push({...sm, model, forceMerge: true});
    }
    endFaces?.();
    const far = new SceneBuffer(buffer.transparentTextures, buffer.textureIdIndexMap, buffer.scrollingLayers, buffer.allPlanes);
    far.roofCutawayGeometry = roofCutawayGeometry;
    yield* addSceneModels(hashBuffer, far, farModels, true, undefined, true);
    const end = globalThis.sceneProbe?.span("locBuffers");
    buffer.appendFarScenery(far);
    end?.();
}

let chunkSignatureScratch = new Float64Array(1024);

function sameSignature(stored, scratch, words) {
    if (!(stored instanceof Float64Array) || stored.length !== words) return false;
    for (let i = 0; i < words; i++) if (stored[i] !== scratch[i]) return false;
    return true;
}

// The cache lives with the worker's current readers, independently of the
// decoded model caches cleared after a full build.
const sceneChunkCaches = new WeakMap();

export function getSceneChunkCache(state) {
    let cache = sceneChunkCaches.get(state);
    if (!cache) sceneChunkCaches.set(state, cache = new SceneChunkCache());
    return cache;
}

export function usesSceneChunks(input) {
    return !input.instance && !input.worldEntity && !input.farOnly && !input.minimapOnly &&
        !input.overrideRenderPos && input.locUpdate !== "door" && !input.doorOnly;
}

// The native adapter supplies these independently of texture slots. Only
// retain the small material sets once per square, never the worker's inputs.
function sameLayout(a, b) {
    const equal = (x, y) => x instanceof Set && x.size === y.size && [...x].every(id => y.has(id));
    return a?.allPlanes === b.allPlanes && equal(a.transparentTextures, b.transparentTextures) &&
        equal(a.scrollingLayers, b.scrollingLayers);
}

function sameRestPoses(models, locations) {
    let at = 0;
    for (let i = 0; i < models.length;) {
        const sm = models[i];
        if (!sm.animated) {
            i++;
            continue;
        }
        const loc = locations[at++];
        if (loc?.index !== i || loc.partCount !== sm.partCount) return false;
        i += sm.partCount;
    }
    return at === locations.length;
}

function rejectionReason(previous, sig, words) {
    if (!(previous instanceof Float64Array)) return "legacy";
    if (previous.length !== words) return "placement";
    for (let i = 0; i < words; i++) {
        if (previous[i] === sig[i]) continue;
        if (i < CHUNK_SIGNATURE_HEADER) return "layout";
        return (i - CHUNK_SIGNATURE_HEADER) % CHUNK_SIGNATURE_WORDS < 3 ? "mesh" : "placement";
    }
    return "placement";
}

export function* addSceneModelsByChunk(modelHashBuf, sceneBuf, sceneModels, minimizeDrawCalls, cache, squareId,
    getHeightBounds, signal, weatherGround = false) {
    const endGroups = globalThis.sceneProbe?.span("modelGroups");
    let textureSlots = sceneBuf.textureIdIndexMap.size;
    for (const [id, index] of sceneBuf.textureIdIndexMap) textureSlots = (Math.imul(textureSlots, 31) + id * 4099 + index) | 0;
    const layout = {allPlanes: sceneBuf.allPlanes, transparentTextures: new Set(sceneBuf.transparentTextures),
        scrollingLayers: new Set(sceneBuf.scrollingLayers)};
    const byChunk = new Map();
    for (const sm of sceneModels) {
        const key = (Math.floor(sm.sceneX / 1024) + 16) * 64 + Math.floor(sm.sceneZ / 1024) + 16;
        const group = byChunk.get(key);
        if (group) group.push(sm);
        else byChunk.set(key, [sm]);
    }
    endGroups?.();

    const modelSignatures = new Map();
    const previous = cache.chunksOf(squareId);
    const placed = [];
    let signatureBytes = 0;
    const priorLayout = previous?.values().next().value?.layout;
    const layoutMatches = previous && sameLayout(priorLayout, layout);
    for (const [key, models] of byChunk) {
        yield;
        signal?.throwIfAborted();
        const endSignature = globalThis.sceneProbe?.span("chunkSignatures");
        const words = CHUNK_SIGNATURE_HEADER + models.length * CHUNK_SIGNATURE_WORDS;
        if (chunkSignatureScratch.length < words) chunkSignatureScratch = new Float64Array(Math.max(words, chunkSignatureScratch.length * 2));
        const sig = chunkSignatureScratch;
        sig[0] = minimizeDrawCalls ? 1 : 0;
        sig[1] = textureSlots;
        sig[2] = VertexBuffer.STRIDE;
        sig[3] = Number(sceneBuf.roofCutawayGeometry);
        sig[4] = Number(weatherGround);
        let at = CHUNK_SIGNATURE_HEADER;
        for (const sm of models) {
            const model = sm.model;
            let hash = modelSignatures.get(model);
            if (hash === undefined) {
                hash = getModelSignature(modelHashBuf, model);
                modelSignatures.set(model, hash);
            }
            sig[at++] = hash; sig[at++] = model.faceCount; sig[at++] = model.verticesCount;
            sig[at++] = sm.interactId; sig[at++] = sm.interactType; sig[at++] = sm.level;
            sig[at++] = sm.planeCullLevel ?? sm.level; sig[at++] = sm.priority;
            sig[at++] = sm.sceneX; sig[at++] = sm.sceneZ; sig[at++] = sm.sceneHeight;
            sig[at++] = sm.roofTile ? 1 : 0; sig[at++] = sm.roofTile?.[0] ?? 0; sig[at++] = sm.roofTile?.[1] ?? 0;
            sig[at++] = sm.heightOffset; sig[at++] = sm.doubleSided ? 1 : 0; sig[at++] = sm.lowDetail ? 1 : 0;
            sig[at++] = sm.forceMerge ? 1 : 0; sig[at++] = sm.groundConforming ? 1 : 0; sig[at++] = sm.contourGround;
            // Reserve the remaining slots for the HD profile and weather canopy.
            sig.fill(0, at, at + 5);
            at += 5;
        }
        const stored = previous?.get(key);
        const compatible = layoutMatches && stored?.layout === priorLayout;
        const match = compatible && sameSignature(stored.signature, sig, words) &&
            sameRestPoses(models, stored.fragment.commands.animatedLocations);
        const signature = match ? stored.signature : sig.slice(0, words);
        signatureBytes += signature.byteLength;
        if (globalThis.sceneProbe) {
            globalThis.sceneProbe.count(!stored ? "chunk.miss" : match ? "chunk.match" : "chunk.reject");
            if (previous && !stored) globalThis.sceneProbe.count("chunk.absent");
            if (stored && !match) {
                const reason = compatible ? rejectionReason(stored.signature, sig, words) : "layout";
                globalThis.sceneProbe.count("chunk.reject." + reason);
            }
        }
        endSignature?.();
        let chunk;
        if (match) {
            const end = globalThis.sceneProbe?.span("locFinalize");
            chunk = sceneBuf.appendFragment(stored.fragment, models);
            end?.();
        } else {
            chunk = yield* sceneBuf.buildChunk(addSceneModels(modelHashBuf, sceneBuf, models, minimizeDrawCalls, getHeightBounds), models);
            globalThis.sceneProbe?.count("chunk.rebuilt");
        }
        globalThis.sceneProbe?.count(match ? "chunk.reusedBytes" : "chunk.rebuiltBytes",
            chunk.vertexCount * VertexBuffer.STRIDE + chunk.indexCount * 4);
        placed.push({key, signature, chunk});
    }
    signal?.throwIfAborted();
    const last = placed.at(-1)?.chunk;
    const stride = VertexBuffer.STRIDE + Number(!!sceneBuf.vertexBuf.faceBias);
    const geometryBytes = !last ? 0 : (last.vertexOffset + last.vertexCount - placed[0].chunk.vertexOffset) * stride +
        (last.indexOffset + last.indexCount - placed[0].chunk.indexOffset) * 4;
    if (!cache.fits(geometryBytes + signatureBytes)) {
        globalThis.sceneProbe?.count("chunk.oversize");
        cache.forget(squareId);
        return;
    }
    const end = globalThis.sceneProbe?.span("locBuffers");
    const fragments = sceneBuf.chunkFragments(placed.map(entry => entry.chunk));
    const next = new Map();
    placed.forEach(({key, signature, chunk}, i) => next.set(key, {
        signature, layout, fragment: fragments[i], vertexByteOffset: chunk.vertexOffset * VertexBuffer.STRIDE,
        vertexOffset: chunk.vertexOffset, indexOffset: chunk.indexOffset,
    }));
    cache.store(squareId, next);
    end?.();
}

// TSPS builds the picker from SceneTileModel.faces and hiddenFaces for
// every full square, including transparent bridge and world-view decks.
export function buildTerrainPickData(scene, height, maxLevel = scene.planes.length - 1) {
    const size = scene.size ?? MAP_SQUARE_SIZE;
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
            const baseFlags = scene.planes[0].renderFlags?.[tile];
            for (let level = 0; level + bridge < scene.planes.length; level++) {
                const source = level + bridge;
                const drawPlane = tileDrawPlane(source, flags?.[tile], scene.planes[source].renderFlags?.[tile]);
                if (!(baseFlags & TILE_FLAG_BRIDGE) && drawPlane > maxLevel) continue;
                // Keep hidden deck faces pickable. Upper surfaces moved to ground
                // only contribute their visible faces, so gaps still click through.
                addTile(x, z, tile, drawPlane, source, drawPlane === level);
                if (level === 0 && bridge) addTile(x, z, tile, 0, 0);
            }
        }
    }
    tileOffsets[size * size] = planes.length;
    return {terrainPickTileOffsets: tileOffsets, terrainPickVertices: Float32Array.from(vertices),
        terrainPickPlanes: Uint8Array.from(planes)};
}

export class SdMapDataLoader {
    modelHashBuf = new ModelHashBuffer();

    buildGeometry(input, signal, transparentTextures, sharedScene) {
        return finishBuild(this.buildGeometrySteps(input, signal, transparentTextures, sharedScene));
    }

    *buildGeometrySteps(input, signal, transparentTextures, sharedScene, state = this) {
        const {scene, level, layers, heights, scrollingLayers, locUpdate, instance, worldEntity, farOnly,
            minimizeDrawCalls, allPlanes, roofCutawayGeometry, hdMaterials, overrideRenderPos} = input;
        const height = heightSampler(scene, level, heights, sharedScene);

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
        const chunkCache = usesSceneChunks(input) ? getSceneChunkCache(state) : undefined;
        if (locUpdate !== "door") {
            Object.assign(result, yield* makeGeometrySteps(scene, level, layers, height, null, transparentTextures,
                {includeTerrain: !locUpdate, farOnly, sharedScene, locGroup: "loc", allPlanes, chunkCache, signal, scrollingLayers, minimizeDrawCalls, modelHashBuf: this.modelHashBuf, roofCutawayGeometry, instance, worldEntity, hdMaterials, overrideRenderPos}));
            if (!locUpdate) {
                const endIndex = globalThis.sceneProbe?.span("terrainIndex");
                result.terrainBounds = geometryBounds(result.floor);
                result.terrainScrollBounds = scrollingGeometryBounds(result.floor, scrollingLayers);
                indexTerrain(result, scene);
                endIndex?.();
                if (farOnly) {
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
                {includeTerrain: false, sharedScene, locGroup: "door", allPlanes, scrollingLayers, minimizeDrawCalls, modelHashBuf: this.modelHashBuf, roofCutawayGeometry, instance});
            endDoors?.();
        }
        return result;
    }

    async prepareAnimations(state, input, signal, scene) {
        const {level, scene: square} = input;
        const locations = [];
        scene.walls = wallOffsets(square, level);
        for (const [index, placement] of square.planes[level].locations.entries()) {
            const record = scene.renderModels.get(placement);
            if (record?.sequence?.seqId >= 0 && !isDoorLocType(square.types[placement[0]])) locations.push({index});
        }
        const tracks = new Map();
        if (locations.length) {
            for (const track of await this.sceneryAnimations(state, input, locations, signal, scene)) {
                if (!tracks.has(track.index)) tracks.set(track.index, []);
                tracks.get(track.index).push(track);
            }
        }
        return tracks;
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

        // A selector refresh or exported square may have only the flat height buffer.
        // Materialise a signed grid lazily, once per plane containing weighted models.
        const contourMaps = [];
        for (const range of locations) {
            signal?.throwIfAborted();
            const [id, tx, tz, shape, angle, models, parent = id, plane = level, override] = placements[range.index];
            const type = builder.locTypeLoader.load(id);
            const modelType = shape === 11 ? 10 : shape >= 5 && shape <= 8 ? 4 : shape;
            const ids = type?.models?.[modelType];
            if (!ids?.length || ids.length !== models.length || models.some((m, i) => m !== ids[i])) continue;
            const placed = scene.types[parent];
            const source = sharedScene?.renderModels.get(placements[range.index])?.sequence ??
                scenerySequence(parent, shape, scene.types[id], placed, override);
            if (source.seqId < 0) continue;
            const [width, length] = angle & 1 ? [placed.length, placed.width] : [placed.width, placed.length];
            const x = tx + width / 2, z = tz + length / 2;
            // The placement owns the footprint, but the visible model owns its contour.
            const weighted = type.contourGroundType === 2;
            const groundPlane = type.contourGroundType > 0 && !weighted ? plane : undefined;
            const h = groundPlane !== undefined ? 0 : centerHeight(x, z, (u, v) => height(u, v, plane));
            const tile = (plane * 64 + tx) * 64 + tz;
            const [dx, dz] = decorationOffset(shape, angle, wallDisplacements.get(tile), diagonalWalls.get(tile));
            // Interaction uses the wall anchor before the render-only seam nudge.
            const [pickX, pickZ] = wallDecorationOffset(shape, angle, wallDisplacements.get(tile) ?? 16);
            const bridge = scene.planes[1]?.renderFlags?.[tx * 64 + tz] & TILE_FLAG_BRIDGE;
            const preparedOrigin = source.prepared ? {tileX: tx, tileY: tz, shape, rotation: angle, locId: parent} : undefined;
            const orientations = sceneryOrientations(shape, angle);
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
                // A weighted pose already contains the slope at this placement.
                const groupKey = weighted ? geometryKey : animationGroupKey(type, entity);
                let group = groups.get(groupKey);
                if (!group) {
                    const buffer = new SceneBuffer(state.transparentTextures, layers);
                    let contour;
                    if (weighted) {
                        const heightMap = sharedScene?.tileHeights[plane] ??
                            (contourMaps[plane] ??= SceneBuilder.projectHeightMap(height, plane));
                        contour = {heightMap, entityX: (x + SCENE_BORDER_SIZE) * 128,
                            entityY: -h * 128, entityZ: (z + SCENE_BORDER_SIZE) * 128};
                    }
                    const anim = await addLocAnimationFrames(buffer, builder.locModelLoader, entity, type, signal, false, contour);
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
                if (weighted) loc.contour = {plane, entityY: -h * 128};
                parts.push({...range, ...group, key, geometryKey, locsAnimated: [loc], offset,
                    groundPlane, depthLayer: plane + (locPriority(shape) & 7), preparedOrigin, randomStart: entity.seqRandomStart,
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

    extractSceneModels(scene, square, selected, extracted, locUpdate) {
        const textures = new Set(square.sourceTextureIds);
        const entities = new Map();
        for (const records of [scene.sceneModels, scene.doorSceneModels]) {
            for (const record of records) entities.set(record.entity, record);
        }
        scene.renderModels = new Map();
        square.objSurfaceHeights = createObjSurfaceHeights();
        for (const [loc, placement] of selected) {
            const render = extracted.get(loc);
            const [id, x, z, shape] = placement;
            const type = square.types[id];
            const door = isDoorLocType(type);
            if (locUpdate === "door" ? !door : locUpdate === "loc" && door) continue;
            const parts = [];
            let height = 0;
            for (const part of loc.models) {
                const entity = entities.get(part);
                const model = entity?.model ?? scene.staticModels.get(part.modelKey);
                if (!model?.faceColors3) continue;
                if (model.faceTextures) for (const texture of model.faceTextures) {
                    if (texture !== -1) textures.add(texture);
                }
                if (!entity && type.supportItems && isObjSurface(shape)) {
                    for (let i = 0; i < model.usedVertexCount; i++) height = Math.max(height, -model.verticesY[i]);
                }
                parts.push({model, rotation: part.rotation, sceneHeight: entity?.sceneHeight ?? loc.centerHeight});
            }
            if (height) {
                for (let dx = 0; dx < render.width; dx++) for (let dz = 0; dz < render.length; dz++)
                    setObjSurfaceHeight(square.objSurfaceHeights, loc.heightLevel, x + dx, z + dz, height);
            }
            if (parts.length) scene.renderModels.set(placement, {parts, render,
                sequence: entities.get(loc.models[0])?.sequence});
        }
        square.sourceTextureIds = square.textureIds.filter(id => textures.has(id));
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
            const projected = new Map();
            builder.projectSquareLocs(square, builder.corePlacements(scene), state.modelIndex, projected);
            delete square.modelIds;
            const {level, sceneryVars = {}, locUpdates, locUpdate, minimapOnly, farOnly} = attempt.input;
            if (!minimapOnly) {
                const extracted = getSceneLocs(scene);
                const selected = new Map();
                const {result, reads} = recordVarReads(VarManager.fromSceneryVars(sceneryVars), tracked =>
                    resolveScenery(square, level, sceneryVars, locUpdates?.locAnimationOverrides, true, tracked,
                        (raw, resolved) => {
                            const loc = projected.get(raw);
                            if (extracted.has(loc)) selected.set(loc, resolved);
                        }));
                attempt.reads = reads;
                attempt.sceneryKey = result.variantKey;
                attempt.plane = result.plane;
                await addLocEntities(scene, builder, sceneryVars, signal, state.transparentTextures, false,
                    {locUpdate, selected, farOnly});
                this.extractSceneModels(scene, square, selected, extracted, locUpdate);
                if (scene.missingModel) square.incomplete = true;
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

// Root coordinates are relative to the packet origin. Only decks need the
// ordinary square grid for local transforms and world-entity addressing.
async function projectTerrain(scene, instance, signal, textureLoader, locUpdate, baseX, baseZ, size) {
    const originX = (instance.regionX - 6) * 8, originY = (instance.regionY - 6) * 8;
    const planes = [], textureIds = new Set();
    let hasTemplate = false;
    for (let level = 0; level < scene.tileHeights.length; level++) {
        signal?.throwIfAborted();
        const plane = {locPlacements: [], present: new Uint8Array(size * size), heights: new Int32Array(size * size), colors: Array(size * size).fill(null),
            underlayCorners: Array((size + 1) ** 2).fill(null), overlays: {}, floorTextures: {},
            renderFlags: {}, locations: [], shadowCorners: []};
        if (!locUpdate && scene.tileUnderlays && scene.tileOverlays) plane.floorIds = new Uint32Array(size * size);
        planes.push(plane);
        if (locUpdate) {
            // Edits replace the interaction index too. Retain bridge flags and
            // occupied floor slots without packing or uploading terrain again.
            for (let x = 0; x < size; x++) for (let z = 0; z < size; z++) {
                const i = x * size + z;
                const flags = scene.tileRenderFlags[level][x][z];
                if (flags) plane.renderFlags[i] = flags;
                if (scene.tileUnderlays[level][x][z] || scene.tileOverlays[level][x][z]) plane.colors[i] = 0;
            }
            continue;
        }
        for (let x = -1; x <= size + 1; x++) {
            const sx = baseX + x - originX;
            if (sx < 0 || sx >= scene.sizeX) continue;
            for (let y = -1; y <= size + 1; y++) {
                const sy = baseZ + y - originY;
                if (sy < 0 || sy >= scene.sizeY) continue;
                const shadow = scene.tileLightOcclusions[level][sx][sy];
                if (shadow) plane.shadowCorners.push([x,y,shadow]);
                if (x < 0 || x > size || y < 0 || y > size) continue;
                const hsl = scene.tileModels[level].blended[sx][sy];
                if (hsl !== -1) plane.underlayCorners[x * (size + 1) + y] = hsl;
                if (x === size || y === size) continue;
                const i = x * size + y;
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
    const map = {square: [baseX >> 6, baseZ >> 6], baseX, baseZ, size, hasTemplate,
        planes, textures: {}, textureScrolls: {}, types: {}, models: {}, objSurfaceHeights: createObjSurfaceHeights(size)};
    if (!locUpdate) Object.assign(map, await textureLoader.squareMaterials(textureIds));
    return map;
}

// Instance edits do not rebuild projected terrain. Read the rotated source
// at its height level on both initial and location-only builds.
function instanceDecorationTile(scene, {heightLevel: level, x, y}, materials) {
    if (!materials || x < 1 || y < 1 || x >= scene.sizeX - 1 || y >= scene.sizeY - 1) return;
    const under = materials.underlays[scene.tileUnderlays[level][x][y] - 1];
    const over = materials.overlays[(scene.tileOverlays[level][x][y] & 32767) - 1];
    const h = scene.tileHeights[level];
    return {underlay: under?.[0] != null || under?.[1] != null, overlay: over?.[0] != null || over?.[1] != null,
        shape: over ? scene.tileShapes[level][x][y] : -1, rotation: over ? scene.tileRotations[level][x][y] : 0,
        corners: [h[x][y], h[x + 1][y], h[x + 1][y + 1], h[x][y + 1]]};
}

export async function projectInstance(scene, input, signal, textureLoader, transparentTextures, floorMaterials) {
    const {instance, locUpdate, worldEntity} = input;
    const originX = (instance.regionX - 6) * 8, originY = (instance.regionY - 6) * 8;
    const squares = new Map();
    let root;
    if (!worldEntity) {
        root = await projectTerrain(scene, instance, signal, textureLoader, locUpdate, originX, originY, scene.sizeX);
        root.collisionDatas = scene.collisionMaps;
        squares.set(root.square.join(","), root);
    } else {
        for (let mx = originX >> 6; mx <= (originX + scene.sizeX - 1) >> 6; mx++) {
            for (let my = originY >> 6; my <= (originY + scene.sizeY - 1) >> 6; my++) {
                const square = await projectTerrain(scene, instance, signal, textureLoader, false, mx * 64, my * 64, 64);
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
            }
        }
    }
    const owner = (x, z) => root ?? squares.get(`${x >> 6},${z >> 6}`);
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
        const square = owner(x, z);
        const key = square.square.join(",");
        if (loc.added) square.hasTemplate = true;
        const plane = square.planes[loc.level];
        const render = renderLocs.get(loc);
        if (!render) continue;
        const localX = x - square.baseX, localZ = z - square.baseZ;
        const parts = loc.models.map(part => [...modelOrigin(loc, render, part, localX, localZ), part.rotation]);
        (plane.locPlacements ??= []).push([loc.id, localX, localZ, loc.type, loc.rotation, [], undefined,
            render.width, render.length, {roofTile: [localX, localZ], logicalLevel: render.logicalLevel, planeCullLevel: render.planeCullLevel,
                groundY: -loc.centerHeight / 128 - 1.5, parts}]);
        const type = scene.locTypeLoader.load(loc.id);
        const door = !(loc.seqOverride >= 0) && isDoorLocType(type);
        const models = (resolvedModels.get(loc) ?? []).slice();
        if ((door && locUpdate !== "loc") || (!door && locUpdate !== "door")) {
            for (const part of loc.models) {
                const model = scene.staticModels.get(part.modelKey);
                if (model?.faceColors3) models.push({model, door, part, interactId: loc.id, sceneHeight: loc.centerHeight});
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
                    const surface = owner(tx, tz);
                    if (surface) setObjSurfaceHeight(surface.objSurfaceHeights, loc.heightLevel, tx - surface.baseX, tz - surface.baseZ, height);
                }
            }
        }
        if (!models.length) continue;
        const vertices = [], alpha = [];
        const biases = models.some(part => part.model.faceBias) ? {opaque: [], alpha: []} : undefined;
        const tex = sceneryTextures.get(key) ?? new Set();
        sceneryTextures.set(key, tex);
        const doubleSided = isRoofLocModelType(loc.type);
        for (const {model: source, part, sceneHeight} of models) {
            const [offsetX, offsetZ] = modelOrigin(loc, render, part, localX, localZ);
            const model = loc.type === 22 ? fitFloorDecoration(source,
                offsetX - localX * 128, offsetZ - localZ * 128, sceneHeight,
                instanceDecorationTile(scene, loc, floorMaterials)) : source;
            sceneBuf.addModelVertices(model, offsetX, sceneHeight, offsetZ, vertices, alpha, tex, doubleSided, biases);
        }
        if (!vertices.length && !alpha.length) continue;
        const {interactId, door: doorGeometry} = models[0];
        const placement = {id: interactId, x, z, rotation: loc.rotation, sizeX: render.width, sizeY: render.length, shape: loc.type};
        const lowDetail = isLowDetailInstanceLoc(scene, loc, type.squareType(), floorMaterials);
        const sceneModel = {
            prepacked: true, modelKey: loc.id, level: loc.heightLevel, interactId,
            faceBias: biases && Int8Array.from(biases.opaque), alphaBias: biases && Int8Array.from(biases.alpha),
            roofTile: [localX, localZ], planeCullLevel: render.planeCullLevel,
            priority: render.priority, lowDetail, doubleSided,
            chunk: modelOrigin(loc, render, models[0].part, localX, localZ)
                .map(coordinate => Math.floor(coordinate / 1024) * 8),
        };
        (plane.staticLocs ??= []).push({...placement, sceneModel, door: doorGeometry, textureIds: true,
            vertices: Float32Array.from(vertices), alpha: Float32Array.from(alpha)});
    }
    const addAnimation = ({placement, part, entity, interactId, preparedOrigin, geometryKey, contour}, anim, packed) => {
        const render = renderLocs.get(placement);
        if (!render) return;
        const x = originX + placement.x, z = originY + placement.y;
        const square = owner(x, z);
        const roofTile = [x - square.baseX, z - square.baseZ];
        const {planeCullLevel, width, length} = render;
        const roof = {roofTile, planeCullLevel, width, length, shape: placement.type,
            depthLayer: placement.heightLevel + (render.priority & 7)};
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
        if (contour) locAnimated.contour = contour;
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
    return root ?? squares;
}
