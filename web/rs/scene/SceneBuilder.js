import { sceneryVisibleOnLevel } from "../../scene_geometry.js";
import { BuildSteps } from "../../common/utils/BuildSteps.js";
import { getLocAnimationOverride, isLocSuppressed, locOverridesBySlot } from "./LocOverride.js";
import { LocModelLoader } from "../config/loctype/LocModelLoader.js";
import { ModelData } from "../model/ModelData.js";
import { LocModelType } from "../config/loctype/LocModelType.js";
import { LocEntity } from "./entity/LocEntity.js";
import { preparedLocSequence, scenerySequence } from "./LocPacketAnimation.js";
import { HEIGHT_MAP_LAYERS, getTileSurfaceKind } from "../../game/scene/TileSurface.js";
import { isInSceneLocBorder, scenerySharesNormals } from "./SceneNormals.js";
import { getMapSquareId } from "../map/MapFileIndex.js";
import { Scene } from "./Scene.js";
import { ByteBuffer } from "../io/ByteBuffer.js";
import { generateHeight } from "../util/HeightCalc.js";
import { CHUNK_SIZE, INSTANCE_CHUNK_COUNT, INSTANCE_SIZE, PLANE_COUNT, deriveRegionsFromTemplates, unpackTemplateChunk, rotateChunkX, rotateChunkY, rotateObjectChunkX, rotateObjectChunkY } from "../../common/instance/InstanceTypes.js";
function locModelShape(type) {
    if (type === 11) return 10;
    if (type >= 5 && type <= 8) return 4;
    return type;
}

export function sceneryOrientations(shape, angle) {
    const reverse = (angle + 2) & 3;
    switch (shape) {
        case 11: return [angle + 4];
        case 2: return [angle + 4, (angle + 1) & 3];
        case 6: return [angle + 4];
        case 7: return [reverse + 4];
        case 8: return [angle + 4, reverse + 4];
        default: return [angle];
    }
}

const wallShadowCorners = [
    [[0, 0], [0, 1]], [[0, 1], [1, 1]], [[1, 0], [1, 1]], [[0, 0], [1, 0]],
];
const diagonalShadowCorners = [[[0, 1]], [[1, 1]], [[1, 0]], [[0, 0]]];

function* locationRecords(data, consumer) {
    if (!data?.length) return;
    globalThis.sceneProbe?.count("loc." + consumer + ".started");
    const buffer = new ByteBuffer(data);
    let id = -1;
    for (let delta; (delta = buffer.readSmart3()) !== 0;) {
        id += delta;
        let position = 0;
        for (let step; (step = buffer.readUnsignedSmart()) !== 0;) {
            position += step - 1;
            const attributes = buffer.readUnsignedByte();
            yield [id, position >> 6 & 63, position & 63, position >> 12, attributes >> 2, attributes & 3];
        }
    }
    globalThis.sceneProbe?.count("loc." + consumer + ".completed");
}

export class SceneBuilder {
    constructor(mapFileLoader, locTypeLoader, locModelLoader) {
        this.locModelLoader = locModelLoader;
        this.locTypeLoader = locTypeLoader;
        this.mapFileLoader = mapFileLoader;
    }
    async *buildInstanceSceneSteps(templateChunks, signal, floorMaterials, locUpdates = {}, baseX = 0, baseY = 0, locUpdate) {
        const archives = await this.loadInstanceRegionArchives(templateChunks, signal);
        const scene = new Scene(PLANE_COUNT, INSTANCE_SIZE, INSTANCE_SIZE);
        globalThis.sceneProbe?.count("scene.instance");
        const terrainRowOffsets = new Map();
        const overrides = locOverridesBySlot(locUpdates, baseX, baseY);
        for (let plane = 0; plane < PLANE_COUNT; plane++) {
            for (let cx = 0; cx < INSTANCE_CHUNK_COUNT; cx++) {
                for (let cy = 0; cy < INSTANCE_CHUNK_COUNT; cy++) {
                    yield;
                    signal?.throwIfAborted();
                    const packed = templateChunks[plane]?.[cx]?.[cy] ?? -1;
                    if (packed === -1) {
                        this.clearTerrainChunk(scene, plane, cx * CHUNK_SIZE, cy * CHUNK_SIZE);
                        continue;
                    }
                    const { plane: sourcePlane, chunkX, chunkY, rotation } = unpackTemplateChunk(packed);
                    const regionId = chunkX >> 3 << 8 | chunkY >> 3;
                    const archive = archives.get(regionId);
                    if (!archive?.terrain) {
                        this.clearTerrainChunk(scene, plane, cx * CHUNK_SIZE, cy * CHUNK_SIZE);
                        continue;
                    }
                    const sourceChunkX = (chunkX & 7) * CHUNK_SIZE;
                    const sourceChunkY = (chunkY & 7) * CHUNK_SIZE;
                    const noiseXOffset = (chunkX - cx) * CHUNK_SIZE;
                    const noiseYOffset = (chunkY - cy) * CHUNK_SIZE;
                    let rowOffsets = terrainRowOffsets.get(archive.terrain);
                    if (!rowOffsets) {
                        rowOffsets = this.indexTerrainRows(scene, archive.terrain);
                        terrainRowOffsets.set(archive.terrain, rowOffsets);
                    }
                    globalThis.sceneProbe?.count("instance.terrainChunk");
                    this.decodeInstanceTerrainChunk(scene, archive.terrain, plane, cx * CHUNK_SIZE, cy * CHUNK_SIZE, sourcePlane, sourceChunkX, sourceChunkY, rotation, noiseXOffset, noiseYOffset, rowOffsets);
                }
            }
        }
        for (let cx = 0; cx < INSTANCE_CHUNK_COUNT; cx++) {
            for (let cy = 0; cy < INSTANCE_CHUNK_COUNT; cy++) {
                const packed = templateChunks[0]?.[cx]?.[cy] ?? -1;
                if (packed === -1) {
                    this.fillMissingTerrain(scene, cx * CHUNK_SIZE, cy * CHUNK_SIZE, CHUNK_SIZE, CHUNK_SIZE);
                }
            }
        }
        if (overrides.added.size || [...archives.values()].some(archive => archive.loc?.length)) {
            await this.locTypeLoader.init(signal);
            for (let plane = 0; plane < PLANE_COUNT; plane++) {
                for (let cx = 0; cx < INSTANCE_CHUNK_COUNT; cx++) {
                    for (let cy = 0; cy < INSTANCE_CHUNK_COUNT; cy++) {
                        yield;
                        signal?.throwIfAborted();
                        const packed = templateChunks[plane]?.[cx]?.[cy] ?? -1;
                        if (packed === -1) continue;
                        const source = unpackTemplateChunk(packed);
                        const regionId = ((source.chunkX >> 3) << 8) | (source.chunkY >> 3);
                        const loc = archives.get(regionId)?.loc;
                        if (loc?.length) globalThis.sceneProbe?.count("instance.locChunk");
                        if (loc?.length) await this.decodeInstanceLocs(scene, loc, plane, cx * CHUNK_SIZE,
                            cy * CHUNK_SIZE, source.plane, (source.chunkX & 7) * CHUNK_SIZE,
                            (source.chunkY & 7) * CHUNK_SIZE, source.rotation, signal, overrides, locUpdate);
                    }
                }
            }
        }
        yield;
        if (floorMaterials && !locUpdate) {
            this.addTileModels(scene, floorMaterials);
            yield;
        }
        this.setFloorCollision(scene);
        if (locUpdate !== "door") scene.light(-50, -10, -50);
        scene.applyBridgeCollision();
        await this.addLocsToBuiltScene(scene, overrides, baseX, baseY, locUpdate === "door", signal);
        return scene;
    }
    static tileModelAt(scene, materials, level, x, y) {
        const underlay = materials.underlays[scene.tileUnderlays[level][x][y] - 1];
        const overlayId = (scene.tileOverlays[level][x][y] & 32767) - 1;
        const overlay = materials.overlays[overlayId];
        if (!underlay && !overlay) return;
        return {underlay, overlay, secondary: materials.secondaryColors?.[overlayId],
            shape: scene.tileShapes[level][x][y], rotation: scene.tileRotations[level][x][y]};
    }

    addTileModels(scene, materials) {
        scene.tileModels = scene.tileUnderlays.map((_, level) => {
            const blended = this.blendUnderlays(scene, level, materials.components);
            const tiles = new Map();
            for (let x = 1; x < scene.sizeX - 1; x++) {
                for (let y = 1; y < scene.sizeY - 1; y++) {
                    const model = SceneBuilder.tileModelAt(scene, materials, level, x, y);
                    if (model) tiles.set(x * scene.sizeY + y, model);
                }
            }
            return {tiles, blended};
        });
    }

    decodeTerrain(scene, data, offsetX, offsetY, baseX, baseY) {
        const buffer = new ByteBuffer(data);
        try {
            for (let level = 0; level < Scene.MAX_LEVELS; level++) {
                for (let x = 0; x < Scene.MAP_SQUARE_SIZE; x++) {
                    for (let y = 0; y < Scene.MAP_SQUARE_SIZE; y++) {
                        this.decodeTerrainTile(scene, buffer, level, offsetX + x, offsetY + y, baseX, baseY, 0);
                    }
                }
            }
        } catch (error) {
            globalThis.sceneProbe?.count("terrain.shortOrFailed");
            // Short world-edge archives leave the rest of the scene at its defaults.
            if (!(error instanceof RangeError) || buffer.offset + 2 < data.byteLength) throw error;
            scene.shortTerrain = true;
        }
    }

    loadSquareTerrainScene(mx, my, signal, consumer = "source") {
        return new BuildSteps(signal).run(this.loadTerrainSteps(mx, my, signal, consumer));
    }

    async readSceneFile(scene, x, y, file) {
        const loader = this.mapFileLoader;
        const name = file === 0 ? "shared.terrain." : "shared.loc.";
        let data;
        try {
            data = file === 0 ? await loader.getTerrainData(x, y) : await loader.getLocData(x, y);
        } catch (error) {
            globalThis.sceneProbe?.count(name + "failed");
            throw error;
        }
        if (data?.length) {
            globalThis.sceneProbe?.count(name + "present");
            return data;
        }
        const groups = loader.mapIndex?.fileIds;
        const absent = groups && !groups[getMapSquareId(x, y)]?.includes(file);
        globalThis.sceneProbe?.count(name + (absent ? "absent" : "missing"));
        // Leave unindexed holes cacheable. An unavailable file must not
        // turn a temporary fallback into a persistent completed record.
        if (!absent) scene.missingFile = true;
    }

    async *loadTerrainSteps(mx, my, signal, consumer) {
        const size = Scene.MAP_SQUARE_SIZE;
        // TSPS builds the core and its six-tile border as one scene.
        const padding = Scene.MAP_SQUARE_BORDER_SIZE;
        const span = size + 2 * padding;
        const baseX = mx * size - padding, baseY = my * size - padding;
        const shared = consumer === "shared";
        const scene = new Scene(Scene.MAX_LEVELS, span, span, shared ? 1 : 0);
        globalThis.sceneProbe?.count("scene.allocated");
        globalThis.sceneProbe?.count("scene." + consumer + ".allocated");
        if (shared && globalThis.sceneProbe) {
            // Each fixed-size row owns its storage. Exclude object and model memory.
            let bytes = 0;
            for (const grid of [scene.tileHeights, scene.tileRenderFlags, scene.tileOverlays, scene.tileUnderlays,
                scene.tileShapes, scene.tileRotations, scene.tileLightOcclusions]) {
                for (const rows of grid) bytes += rows.length * rows[0].byteLength;
            }
            for (const map of scene.collisionMaps) bytes += map.flags.byteLength;
            globalThis.sceneProbe.peak("shared.gridBytes", bytes);
        }
        const empty = [];
        for (let x = Math.max(0, mx - 1); x <= Math.min(255, mx + 1); x++) {
            for (let y = Math.max(0, my - 1); y <= Math.min(255, my + 1); y++) {
                if (shared) yield;
                signal?.throwIfAborted();
                const data = shared ? await this.readSceneFile(scene, x, y, 0) :
                    await this.mapFileLoader.getTerrainData(x, y);
                signal?.throwIfAborted();
                if (data) {
                    globalThis.sceneProbe?.count("terrain." + consumer + ".started");
                    const endDecode = globalThis.sceneProbe?.span("terrain." + consumer);
                    this.decodeTerrain(scene, data, x * size - baseX, y * size - baseY, baseX, baseY);
                    endDecode?.();
                } else if (x === mx && y === my) throw new Error(`Missing terrain for square ${mx},${my}`);
                else empty.push([x, y]);
            }
        }
        for (const [x, y] of empty) {
            if (shared) yield;
            const startX = Math.max(0, x * size - baseX);
            const startY = Math.max(0, y * size - baseY);
            const endX = Math.min(span, (x + 1) * size - baseX);
            const endY = Math.min(span, (y + 1) * size - baseY);
            for (let level = 0; level < Scene.MAX_LEVELS; level++) {
                this.loadEmptyTerrain(scene, level, startX, startY, endX, endY);
            }
        }
        return scene;
    }

    // The ordinary worker owns this grid until all consumers finish.
    async *buildSceneSteps(square, materials, input, signal) {
        const endTerrain = globalThis.sceneProbe?.span("terrain");
        const scene = yield* this.loadTerrainSteps(...square.square, signal, "shared");
        endTerrain?.();
        const [mx, my] = square.square;
        const size = Scene.MAP_SQUARE_SIZE, padding = Scene.MAP_SQUARE_BORDER_SIZE;
        scene.baseX = mx * size - padding;
        scene.baseY = my * size - padding;
        scene.doorOnly = input.locUpdate === "door";
        scene.noModels = scene.doorOnly || !!input.minimapOnly;
        scene.locTypeLoader = this.locTypeLoader;
        const changes = input.sceneLocUpdates ?? input.locUpdates ?? {};
        const overrides = locOverridesBySlot(changes, scene.baseX, scene.baseY);
        // A deletion of a transient spawn can leave a suppression that matches
        // no archive record. Prove absence on the complete core before retiring it.
        if (changes.locOverrides?.length) {
            scene.unmatched = new Set(changes.locOverrides.filter(loc =>
                (loc.x >> 6) === mx && (loc.y >> 6) === my && Number.isInteger(loc.locId)));
        }
        await this.locTypeLoader.init(signal);
        const endLocs = globalThis.sceneProbe?.span("sharedPlacements");
        for (let x = Math.max(0, mx - 1); x <= Math.min(255, mx + 1); x++) {
            for (let y = Math.max(0, my - 1); y <= Math.min(255, my + 1); y++) {
                yield;
                signal.throwIfAborted();
                const data = await this.readSceneFile(scene, x, y, 1);
                signal.throwIfAborted();
                await this.decodeRegionLocs(data, x - mx, y - my, signal, square, scene, overrides);
            }
        }
        endLocs?.();
        yield;
        // Keep original render planes for Scene.light and SceneBuffer.
        // Only collision links move down.
        const endProjection = globalThis.sceneProbe?.span("sharedProjection");
        this.projectSquareTerrain(scene, square, materials, true);
        if (scene.shortTerrain || scene.missingFile) square.incomplete = true;
        this.setFloorCollision(scene);
        endProjection?.();
        if (!scene.noModels) scene.light(-50, -10, -50);
        scene.applyBridgeCollision();
        await this.addLocsToBuiltScene(scene, overrides, scene.baseX, scene.baseY, scene.noModels, signal, input.minimapOnly);
        globalThis.sceneProbe?.count("shared.placements", scene.locations.length);
        yield;
        return scene;
    }

    async addLocsToBuiltScene(scene, overrides, baseX, baseY, noModels, signal, skipLighting = false) {
        if (!overrides.added.size) return;
        for (const loc of overrides.added.values()) {
            signal?.throwIfAborted();
            const x = loc.x - baseX, y = loc.y - baseY;
            if (x <= 0 || y <= 0 || x >= scene.sizeX - 1 || y >= scene.sizeY - 1) continue;
            await this.addLocToBuiltScene(scene, overrides, loc, x, y, noModels);
        }
        if (!skipLighting) scene.light(-50, -10, -50);
    }

    async addLocToBuiltScene(scene, overrides, loc, x, y, noModels) {
        // Bridge collision is already linked. Heights and the native render
        // placement still use the original map plane.
        const level = loc.level + Number(!!(scene.tileRenderFlags[1][x][y] & 2));
        if (level < 0 || level >= scene.tileHeights.length) return;
        const seq = getLocAnimationOverride(overrides, loc.locId, x, y, loc.level, loc.shape, loc.rotation);
        const added = await this.addLoc(scene, level, x, y, loc.locId, loc.shape, loc.rotation, loc.level,
            seq, seq === undefined ? undefined : false, level, noModels);
        if (added) {
            added.serverLevel = loc.level;
            added.added = true;
        }
    }

    *corePlacements(scene) {
        const padding = Scene.MAP_SQUARE_BORDER_SIZE;
        for (const loc of scene.locations) {
            const {id, x, y, level, type, rotation} = loc;
            if (isInSceneLocBorder(x - padding, y - padding)) continue;
            yield [id, x - padding, y - padding, level, type, rotation, loc];
        }
    }

    async buildSquareTerrain(square, materials, signal) {
        const endTerrain = globalThis.sceneProbe?.span("terrain");
        const scene = await this.loadSquareTerrainScene(...square.square, signal);
        this.projectSquareTerrain(scene, square, materials);
        endTerrain?.();
    }

    projectSquareTerrain(scene, square, materials, shared = false) {
        const size = Scene.MAP_SQUARE_SIZE;
        const padding = Scene.MAP_SQUARE_BORDER_SIZE;
        const span = scene.sizeX;
        square.terrainBorder = this.packTerrainBorder(scene, materials);
        square.terrainBorderBridges = Uint8Array.from({length: span * span}, (_, index) =>
            Number(!!(scene.tileRenderFlags[1][index % span][Math.floor(index / span)] & 2)));

        if (!shared) square.terrainBorderRenderFlags = scene.tileRenderFlags.map(rows => {
            const flags = new Uint8Array(span * span);
            for (let x = 0; x < span; x++) flags.set(rows[x], x * span);
            return flags;
        });

        const textures = new Set(square.sourceTextureIds);
        square.planes.forEach((plane, level) => {
            plane.underlayRows = scene.tileUnderlays[level];
            plane.floorIds = new Uint32Array(size * size);
            plane.heights = [];
            plane.colors = [];
            plane.renderFlags = {};
            plane.floorTextures = {};
            plane.overlays = {};
            for (let x = padding; x < size + padding; x++) {
                for (let y = padding; y < size + padding; y++) {
                    const tile = (x - padding) * size + y - padding;
                    plane.floorIds[tile] = (scene.tileUnderlays[level][x][y] << 16) |
                        (scene.tileOverlays[level][x][y] & 32767);
                    const underlay = materials.underlays[scene.tileUnderlays[level][x][y] - 1];
                    const overlay = materials.overlays[(scene.tileOverlays[level][x][y] & 32767) - 1];
                    const flags = scene.tileRenderFlags[level][x][y];
                    plane.heights.push(Math.abs(scene.tileHeights[level][x][y]));
                    plane.colors.push(underlay?.[0] ?? null);
                    if (flags) plane.renderFlags[tile] = flags;
                    if (underlay?.[1] != null) {
                        plane.floorTextures[tile] = underlay[1];
                        textures.add(underlay[1]);
                    }
                    if (overlay) {
                        plane.overlays[tile] = [...overlay, scene.tileShapes[level][x][y], scene.tileRotations[level][x][y],
                            materials.secondaryColors?.[(scene.tileOverlays[level][x][y] & 32767) - 1]];
                        if (overlay[1] != null) textures.add(overlay[1]);
                    }
                }
            }
        });
        square.sourceTextureIds = square.textureIds.filter(id => textures.has(id));
        if (scene.doorOnly) {
            for (const plane of square.planes) delete plane.underlayRows;
            return;
        }
        // Keep the padded blends for the initial minimap and project the same corners for geometry.
        if (shared) this.addTileModels(scene, materials);
        this.blendSquareUnderlays(square, materials.components, padding, scene.tileModels);
    }

    loadEmptyTerrain(scene, level, startX, startY, endX, endY) {
        const heights = scene.tileHeights[level];
        const below = scene.tileHeights[level - 1];
        for (let x = startX; x < endX; x++) {
            for (let y = startY; y < endY; y++) {
                heights[x][y] = below ? below[x][y] - Scene.UNITS_LEVEL_HEIGHT : 0;
            }
        }
        if (startX > 0) {
            for (let y = startY + 1; y < endY; y++) heights[startX][y] = heights[startX - 1][y];
        }
        if (startY > 0) {
            for (let x = startX + 1; x < endX; x++) heights[x][startY] = heights[x][startY - 1];
        }
        // TSPS prefers the west seam, then south, then the shared corner.
        for (const [dx, dy] of [[-1, 0], [0, -1], [-1, -1]]) {
            const x = startX + dx, y = startY + dy;
            if (x < 0 || y < 0 || heights[x][y] === (below?.[x][y] ?? 0)) continue;
            heights[startX][startY] = heights[x][y];
            break;
        }
    }

    packTerrainBorder(scene, materials) {
        const size = scene.sizeX;
        const area = size * size;
        const data = new Int16Array(HEIGHT_MAP_LAYERS * area);
        for (let z = 0; z < size; z++) {
            for (let x = 0; x < size; x++) {
                const index = z * size + x;
                const bridge = Number(!!(scene.tileRenderFlags[1][x][z] & 2));
                for (let level = 0; level < Scene.MAX_LEVELS; level++) {
                    data[level * area + index] = Math.abs(scene.tileHeights[level][x][z]) /
                        Scene.UNITS_TILE_HEIGHT_BASIS;
                    const surfaceLevel = level + bridge;
                    if (surfaceLevel >= Scene.MAX_LEVELS) continue;
                    const underlay = materials.underlays[scene.tileUnderlays[surfaceLevel][x][z] - 1];
                    const overlay = materials.overlays[(scene.tileOverlays[surfaceLevel][x][z] & 32767) - 1];
                    const shape = overlay ? scene.tileShapes[surfaceLevel][x][z] : -1;
                    const rotation = overlay ? scene.tileRotations[surfaceLevel][x][z] : 0;
                    data[(Scene.MAX_LEVELS + level) * area + index] = getTileSurfaceKind(shape, rotation,
                        underlay?.[0] != null || underlay?.[1] != null, overlay?.[0] != null || overlay?.[1] != null);
                }
            }
        }
        return data;
    }

    blendSquareUnderlays(square, components, offset = 4, tileModels) {
        const tileUnderlays = square.planes.map(plane => plane.underlayRows);
        const size = square.size;
        const span = tileUnderlays[0].length;
        const scene = {sizeX: span, sizeY: span, tileUnderlays};
        square.planes.forEach((plane, level) => {
            const colors = tileModels?.[level].blended ?? this.blendUnderlays(scene, level, components);
            plane.underlayCorners = [];
            for (let x = offset; x <= size + offset; x++) {
                for (let y = offset; y <= size + offset; y++) {
                    const color = colors[x][y];
                    plane.underlayCorners.push(color === -1 ? null : color);
                }
            }
            delete plane.underlayRows;
        });
    }

    // Use the destination neighbourhood, including adjacent template chunks.
    blendUnderlays(scene, level, components) {
        const channels = Array.from({length: 5}, () => new Int32Array(scene.sizeY));
        const colors = Array.from({length: scene.sizeX}, () => new Int32Array(scene.sizeY).fill(-1));
        for (let x = -5; x < scene.sizeX; x++) {
            for (let y = 0; y < scene.sizeY; y++) {
                const east = components[scene.tileUnderlays[level][x + 5]?.[y]];
                const west = components[scene.tileUnderlays[level][x - 5]?.[y]];
                for (let c = 0; c < channels.length; c++) {
                    channels[c][y] += (east?.[c] ?? 0) - (west?.[c] ?? 0);
                }
            }
            if (x < 0) continue;
            const sums = new Int32Array(5);
            for (let y = -5; y < scene.sizeY; y++) {
                for (let c = 0; c < sums.length; c++) {
                    sums[c] += (channels[c][y + 5] ?? 0) - (channels[c][y - 5] ?? 0);
                }
                if (y < 0 || !scene.tileUnderlays[level][x][y] || !sums[4]) continue;
                const hue = Math.trunc(256 * sums[0] / sums[3]);
                let saturation = Math.trunc(sums[1] / sums[4]);
                const light = Math.trunc(sums[2] / sums[4]);
                for (const threshold of [179,192,217,243]) if (light > threshold) saturation >>= 1;
                colors[x][y] = ((Math.trunc(hue / 4) & 63) << 10) | (saturation >> 5 << 7) | (light >> 1);
            }
        }
        return colors;
    }

    decodeLocs(square, data, modelIndex, locUpdates = {}) {
        const overrides = locOverridesBySlot(locUpdates, (square.square?.[0] ?? 0) * 64, (square.square?.[1] ?? 0) * 64);
        const placements = [...locationRecords(data, "core")].filter(([id, x, y, level, shape, rotation]) => {
            const bridge = !!(square.planes[1]?.renderFlags?.[x * 64 + y] & 2);
            return !isLocSuppressed(overrides, id, x, y, level - Number(bridge), shape, rotation);
        });
        for (const loc of overrides.added.values()) {
            const x = loc.x & 63, y = loc.y & 63;
            const bridge = !!(square.planes[1]?.renderFlags?.[x * 64 + y] & 2);
            const level = loc.level + Number(bridge);
            if (square.planes[level]) placements.push([loc.locId, x, y, level, loc.shape, loc.rotation]);
        }
        return this.projectSquareLocs(square, placements, modelIndex);
    }

    projectSquareLocs(square, placements, modelIndex, projected) {
        const ids = new Set();
        const selections = new Map();
        const select = (loc, shape) => {
            square.types[loc.id] ??= loc.squareType();
            const key = loc.id * 64 + shape;
            if (!selections.has(key)) {
                const parts = loc.models?.[shape] ?? [];
                const models = parts.every(id => modelIndex[id]) ? parts : [];
                for (const id of models) ids.add(id);
                selections.set(key, {models, retexture: square.types[loc.id].retexture});
            }
            return selections.get(key).models;
        };
        for (const [id, x, y, level, type, rotation, source] of placements) {
            const loc = this.locTypeLoader.load(id);
            if (!loc) continue;
            const shape = locModelShape(type);
            const models = select(loc, shape);
            const placement = [id, x, y, type, rotation, models];
            if (type <= 3 || type >= 9 && type <= 22) {
                (square.planes[level].minimapLocs ??= []).push([id, x, y, type, rotation]);
            }
            if (loc.transforms) {
                const variants = {};
                for (const target of loc.transforms) {
                    const variant = this.locTypeLoader.load(target);
                    if (variant) variants[target] = select(variant, shape);
                }
                placement.push(variants);
            } else if (!models.length) continue;
            square.planes[level].locations.push(placement);
            projected?.set(placement, source);
        }
        square.modelIds = [...ids];
        return selections;
    }

    setFloorCollision(scene) {
        for (let level = 0; level < scene.collisionMaps.length; level++) {
            for (let x = 0; x < scene.sizeX; x++) {
                for (let y = 0; y < scene.sizeY; y++) {
                    if (!(scene.tileRenderFlags[level][x][y] & 1)) continue;
                    const collisionLevel = level - Number(!!(scene.tileRenderFlags[1][x][y] & 2));
                    scene.collisionMaps[collisionLevel]?.setBlockedByFloor(x, y);
                }
            }
        }
    }

    addLocCollision(collisionMap, loc, x, y, type, rotation) {
        if (!collisionMap || !loc?.clipType) return;
        if (type === LocModelType.FLOOR_DECORATION) {
            if (loc.clipType === 1) collisionMap.setBlockedByFloorDec(x, y);
        } else if (type <= LocModelType.WALL_RECT_CORNER) {
            collisionMap.addWall(x, y, type, rotation, loc.blocksProjectile);
        } else if (type >= LocModelType.WALL_DIAGONAL && type <= LocModelType.NORMAL_DIAGIONAL) {
            const sizeX = rotation & 1 ? loc.sizeY : loc.sizeX;
            const sizeY = rotation & 1 ? loc.sizeX : loc.sizeY;
            collisionMap.addLoc(x, y, sizeX, sizeY, loc.blocksProjectile);
        }
    }

    async buildSquareCollision(square, locUpdates, signal) {
        const [mx, mz] = square.square;
        const size = Scene.MAP_SQUARE_SIZE;
        const border = Scene.MAP_SQUARE_BORDER_SIZE;
        const span = size + 2 * border;
        const baseX = mx * size - border, baseY = mz * size - border;
        const scene = new Scene(Scene.MAX_LEVELS, span, span);
        globalThis.sceneProbe?.count("scene.allocated");
        globalThis.sceneProbe?.count("scene.collision.allocated");
        for (const [level, flags] of square.terrainBorderRenderFlags.entries()) {
            for (let x = 0; x < span; x++) scene.tileRenderFlags[level][x].set(flags.subarray(x * span, (x + 1) * span));
        }
        const overrides = locOverridesBySlot(locUpdates, baseX, baseY);
        const regions = [];
        for (let x = Math.max(0, mx - 1); x <= Math.min(255, mx + 1); x++) {
            for (let y = Math.max(0, mz - 1); y <= Math.min(255, mz + 1); y++) regions.push([x, y]);
        }
        const archives = await Promise.all(regions.map(([x, y]) => this.mapFileLoader.getLocData(x, y)));
        signal.throwIfAborted();
        for (const [index, [rx, ry]] of regions.entries()) {
            for (const [id, localX, localY, level, type, rotation] of locationRecords(archives[index], "collision")) {
                const x = localX + rx * size - baseX, y = localY + ry * size - baseY;
                if (x <= 0 || y <= 0 || x >= span - 1 || y >= span - 1) continue;
                const serverLevel = level - Number(!!(scene.tileRenderFlags[1][x][y] & 2));
                if (!isLocSuppressed(overrides, id, x, y, serverLevel, type, rotation)) {
                    this.addLocCollision(scene.collisionMaps[level], this.locTypeLoader.load(id), x, y, type, rotation);
                }
            }
        }
        this.setFloorCollision(scene);
        scene.applyBridgeCollision();
        await this.addLocsToBuiltScene(scene, overrides, baseX, baseY, true, signal, true);
        return scene.collisionMaps;
    }

    async buildMinimapScene(mapX, mapY, materials, locUpdates, signal) {
        const endMinimap = globalThis.sceneProbe?.span("minimapScene");
        const scene = await this.loadSquareTerrainScene(mapX, mapY, signal, "minimap");
        const size = Scene.MAP_SQUARE_SIZE;
        const border = Scene.MAP_SQUARE_BORDER_SIZE;
        const baseX = mapX * size - border, baseY = mapY * size - border;
        const overrides = locOverridesBySlot(locUpdates, baseX, baseY);
        const inside = (x, y) => x > 0 && y > 0 && x < scene.sizeX - 1 && y < scene.sizeY - 1;
        const append = (id, x, y, level, type, rotation) => {
            if (level >= 0 && level < Scene.MAX_LEVELS && this.locTypeLoader.load(id)) {
                scene.locations.push({id, x, y, level, type, rotation});
            }
        };

        const regions = [];
        for (let x = Math.max(0, mapX - 1); x <= Math.min(255, mapX + 1); x++) {
            for (let y = Math.max(0, mapY - 1); y <= Math.min(255, mapY + 1); y++) regions.push([x, y]);
        }
        const archives = await Promise.all(regions.map(([x, y]) => this.mapFileLoader.getLocData(x, y)));
        signal.throwIfAborted();
        for (const [index, [regionX, regionY]] of regions.entries()) {
            for (const [id, localX, localY, level, type, rotation] of locationRecords(archives[index], "minimap")) {
                const x = regionX * size + localX - baseX, y = regionY * size + localY - baseY;
                if (!inside(x, y)) continue;
                const serverLevel = level - Number(!!(scene.tileRenderFlags[1][x][y] & 2));
                if (!isLocSuppressed(overrides, id, x, y, serverLevel, type, rotation)) {
                    append(id, x, y, level, type, rotation);
                }
            }
        }
        for (const loc of overrides.added.values()) {
            const x = loc.x - baseX, y = loc.y - baseY;
            if (!inside(x, y)) continue;
            const level = loc.level + Number(!!(scene.tileRenderFlags[1][x][y] & 2));
            append(loc.locId, x, y, level, loc.shape, loc.rotation);
        }
        this.addTileModels(scene, materials);
        endMinimap?.();
        return scene;
    }

    static projectHeightMap(height, plane, grid, size = Scene.MAP_SQUARE_SIZE, pad = Scene.MAP_SQUARE_BORDER_SIZE) {
        const span = size + pad * 2 + 1;
        grid ??= Array.from({length: span}, () => new Int32Array(span));
        for (let u = 0; u < span; u++) for (let v = 0; v < span; v++) {
            grid[u][v] = Math.round(-128 * height(u - pad, v - pad, plane));
        }
        return grid;
    }

    // Synchronous exported squares already contain resolved mesh IDs. Decode
    // that input at the boundary and share the cache model transforms and light pass.
    static buildProjectedScene(square, level, height, onlyPlacement, allPlanes) {
        const pad = Scene.MAP_SQUARE_BORDER_SIZE, size = Scene.MAP_SQUARE_SIZE + pad * 2;
        const scene = new Scene(Scene.MAX_LEVELS, size, size);
        const sources = new Map();
        const renderModels = new Map();
        const heights = new Set();
        function place(source, placement, plane, core) {
            const [id, x, z, shape, angle, ids, parent = id, mapLevel = plane, override] = placement;
            if (!ids?.length) return;
            const def = source.types[id], base = source.types[parent] ?? def;
            const sizeX = angle & 1 ? base.length : base.width;
            const sizeY = angle & 1 ? base.width : base.length;
            const tx = x + pad, ty = z + pad;
            if (!scene.isWithinBounds(mapLevel, tx, ty)) return;
            const type = locModelShape(shape);
            const mergeNormals = onlyPlacement === null && def.mergeNormals && id === parent &&
                (shape < 4 || shape >= 9) && scenerySequence(parent, shape, def, base, override).seqId < 0;
            const contourGroundType = def.contourLimit ? 2 : def.contourGround ? 1 : def.groundConforming ? 4 : 0;
            const loc = {id, models: {[type]: ids}, isRotated: def.mirror, mergeNormals,
                contourGroundType, contourGroundParam: def.contourLimit,
                resize: def.resize, offset: def.offset, ambient: def.ambient, contrast: def.contrast,
                recolor: Object.entries(def.recolor ?? {}).map(pair => pair.map(Number)),
                retexture: Object.entries(def.retexture ?? {}).map(pair => pair.map(Number))};
            for (const l of contourGroundType === 4 ? [mapLevel, mapLevel + 1] : [mapLevel]) {
                if (heights.has(l) || l >= square.planes.length) continue;
                heights.add(l);
                SceneBuilder.projectHeightMap(height, l, scene.tileHeights[l]);
            }
            const entityX = tx * 128 + sizeX * 64, entityZ = ty * 128 + sizeY * 64;
            const grid = scene.tileHeights[mapLevel];
            const left = entityX >> 7, right = (entityX + 127) >> 7;
            const bottom = entityZ >> 7, top = (entityZ + 127) >> 7;
            const sceneHeight = (grid[left]?.[bottom] + grid[left]?.[top] + grid[right]?.[bottom] + grid[right]?.[top]) >> 2;
            const contour = {heightMap: grid, heightMapAbove: scene.tileHeights[mapLevel + 1], entityX, entityZ, entityY: sceneHeight};
            let loader = sources.get(source);
            if (!loader) {
                loader = new LocModelLoader({getModel: id => source.models?.[id] && ModelData.fromMesh(source.models[id])});
                sources.set(source, loader);
            }
            const models = [];
            for (const rotation of sceneryOrientations(shape, angle)) {
                const model = loader.getModel(loc, type, rotation, contour);
                if (!model) continue;
                const modelKey = scene.staticModels.size;
                scene.staticModels.set(modelKey, model);
                models.push({modelKey, rotation, sceneHeight});
            }
            scene.locations.push({x: tx, y: ty, level: mapLevel, type: shape, sizeX, sizeY, models});
            if (core) renderModels.set(placement, {parts: models});
        }
        for (const [index, placement] of square.planes[level].locations.entries()) {
            if (onlyPlacement === null || index === onlyPlacement) place(square, placement, level, true);
        }
        if (onlyPlacement === null) {
            // Single-floor exports still receive light from adjacent floors.
            // Resolved visible placements are already present on the active floor.
            if (!allPlanes) {
                const adjacent = new Set();
                for (const plane of heights) {
                    if (plane > 0) adjacent.add(plane - 1);
                    if (plane + 1 < square.planes.length) adjacent.add(plane + 1);
                }
                adjacent.delete(level);
                for (const plane of adjacent) {
                    for (const placement of square.planes[plane].locations ?? []) {
                        const [id, x, z, shape] = placement;
                        if (!scenerySharesNormals(square.types[id], shape)) continue;
                        if (!sceneryVisibleOnLevel(square, level, plane, x * 64 + z)) place(square, placement, plane, false);
                    }
                }
            }
            for (const border of square.normalBorders ?? []) {
                for (const placement of border.locations) place(border, placement, level, false);
            }
            scene.light(-50, -10, -50);
        }
        for (const {parts} of renderModels.values()) {
            for (const part of parts) part.model = scene.staticModels.get(part.modelKey);
        }
        return renderModels;
    }

    async buildLocBorders(square, locUpdates, modelIndex, signal) {
        // Match SceneBuilder.decodeLocs in the padded TSPS scene. The outermost
        // tile is reserved for height/shadow sampling.
        const [mx, mz] = square.square;
        const size = Scene.MAP_SQUARE_SIZE;
        const border = Scene.MAP_SQUARE_BORDER_SIZE;
        const span = size + 2 * border;
        const overrides = locOverridesBySlot(locUpdates, mx * size, mz * size);
        const locations = [], types = {};
        const ids = new Set();
        const bridge = (x, z) => square.terrainBorderBridges[(z + border) * span + x + border];
        const append = (id, x, z, level, shape, rotation, serverLevel) => {
            if (level >= Scene.MAX_LEVELS ||
                getLocAnimationOverride(overrides, id, x, z, serverLevel, shape, rotation) >= 0) return;
            const loc = this.locTypeLoader.load(id);
            const type = loc?.squareType();
            if (!type || !scenerySharesNormals(type, shape)) return;
            const modelIds = loc.models?.[locModelShape(shape)] ?? [];
            if (!modelIds.length || !modelIds.every(model => modelIndex[model])) return;
            locations.push([id, x, z, shape, rotation, modelIds, id, level]);
            types[id] = type;
            for (const model of modelIds) ids.add(model);
        };
        const regions = [];
        for (let x = Math.max(0, mx - 1); x <= Math.min(255, mx + 1); x++) {
            for (let z = Math.max(0, mz - 1); z <= Math.min(255, mz + 1); z++) {
                if (x !== mx || z !== mz) regions.push([x, z]);
            }
        }
        const archives = await Promise.all(regions.map(([x, z]) => this.mapFileLoader.getLocData(x, z)));
        signal.throwIfAborted();
        for (const [index, [rx, rz]] of regions.entries()) {
            for (const [id, tileX, tileZ, level, shape, rotation] of locationRecords(archives[index], "borders")) {
                const x = tileX + (rx - mx) * size;
                const z = tileZ + (rz - mz) * size;
                if (!isInSceneLocBorder(x, z)) continue;
                const serverLevel = level - bridge(x, z);
                if (!isLocSuppressed(overrides, id, x, z, serverLevel, shape, rotation)) {
                    append(id, x, z, level, shape, rotation, serverLevel);
                }
            }
        }
        for (const loc of overrides.added.values()) {
            const x = loc.x - mx * size, z = loc.y - mz * size;
            if (isInSceneLocBorder(x, z)) append(loc.locId, x, z, loc.level + bridge(x, z), loc.shape, loc.rotation, loc.level);
        }
        return {locations, types, modelIds: [...ids]};
    }

    async buildSquareShadows(square, signal) {
        const [mx, my] = square.square;
        for (const plane of square.planes) plane.shadowCorners = [];
        for (let dx = -1; dx <= 1; dx++) {
            for (let dy = -1; dy <= 1; dy++) {
                if (mx + dx < 0 || mx + dx > 255 || my + dy < 0 || my + dy > 255) continue;
                signal.throwIfAborted();
                const data = await this.mapFileLoader.getLocData(mx + dx, my + dy);
                await this.decodeRegionLocs(data, dx, dy, signal, square);
            }
        }
    }

    // The archive-only shadow export has no live overrides. The shared
    // scene casts shadows only for placements admitted before bridge linking.
    async decodeRegionLocs(data, dx, dy, signal, square, scene, overrides) {
        const size = Scene.MAP_SQUARE_SIZE;
        const span = size + 3;
        const padding = Scene.MAP_SQUARE_BORDER_SIZE;
        const corners = scene ? undefined : new Map();
        const write = (level, x, y, strength) => {
            if (scene) {
                const row = scene.tileLightOcclusions[level][x + padding];
                if (row && strength > row[y + padding]) row[y + padding] = strength;
                return;
            }
            if (!strength || x < -1 || y < -1 || x > size + 1 || y > size + 1) return;
            const key = (level * span + x + 1) * span + y + 1;
            corners.set(key, Math.max(corners.get(key) ?? 0, strength));
        };
        for (const [id, localX, localY, level, type, rotation] of locationRecords(data, scene ? "shared" : "shadows")) {
            if (level < 0 || level >= Scene.MAX_LEVELS) throw new Error("Invalid location plane");
            const x = localX + dx * size, y = localY + dy * size;
            let placed;
            if (scene && x > -padding && y > -padding && x < size + padding - 1 && y < size + padding - 1) {
                const sx = x + padding, sy = y + padding;
                const serverLevel = level - Number(!!(scene.tileRenderFlags[1][sx][sy] & 2));
                if (!dx && !dy && scene.unmatched?.size) {
                    for (const loc of overrides.removed.get(`${sx},${sy},${serverLevel},${type}`) ?? []) {
                        if (loc.locId === id && loc.rotation === rotation) scene.unmatched.delete(loc);
                    }
                }
                if ((!overrides.added.size && !overrides.removed.size) ||
                    !isLocSuppressed(overrides, id, sx, sy, serverLevel, type, rotation)) {
                    signal.throwIfAborted();
                    const seq = getLocAnimationOverride(overrides, id, sx, sy, serverLevel, type, rotation);
                    placed = await this.addLoc(scene, level, sx, sy, id, type, rotation, level,
                        seq, seq === undefined ? undefined : false, level, scene.noModels);
                    if (placed) {
                        placed.serverLevel = serverLevel;
                        placed.added = false;
                    }
                } else {
                    continue;
                }
            }
            if (scene && (!placed || scene.noModels)) continue;
            if (type !== 0 && type !== 1 && type !== 3 && type !== 10 && type !== 11) continue;
            const low = scene ? -padding : -1, high = size - low;
            if (x > high || y > high) continue;
            const loc = this.locTypeLoader.load(id);
            if (!loc?.clipped || !loc.models?.[locModelShape(type)]?.length) continue;
            if (type < 10) {
                const offsets = type === 0 ? wallShadowCorners : diagonalShadowCorners;
                for (const [u, v] of offsets[rotation]) write(level, x + u, y + v, 50);
                continue;
            }
            const endX = x + (rotation & 1 ? loc.sizeY : loc.sizeX);
            const endY = y + (rotation & 1 ? loc.sizeX : loc.sizeY);
            if (endX < low || endY < low) continue;
            signal.throwIfAborted();
            let model = scene?.staticModels.get(placed.models[0].modelKey);
            if (!scene && loc.seqId === -1 && !loc.transforms && !loc.mergeNormals) {
                model = await this.locModelLoader.getModel(loc, 10, rotation + (type === 11 ? 4 : 0));
            }
            const strength = model?.faceColors3 ? Math.min(30, model.getXZRadius() >> 2) : 15;
            for (let u = Math.max(low, x); u <= Math.min(endX, high); u++) {
                for (let v = Math.max(low, y); v <= Math.min(endY, high); v++) write(level, u, v, strength);
            }
        }
        if (scene) return;
        for (const key of [...corners.keys()].sort((a, b) => a - b)) {
            const row = Math.floor(key / span);
            square.planes[Math.floor(row / span)].shadowCorners.push([row % span - 1, key % span - 1, corners.get(key)]);
        }
    }

    async decodeInstanceLocs(scene, data, targetPlane, chunkSceneX, chunkSceneY, sourcePlane,
                       sourceChunkX, sourceChunkY, rotation, signal, overrides, locUpdate) {
        const buffer = new ByteBuffer(data);
        let id = -1;
        let idDelta;
        while ((idDelta = buffer.readSmart3()) !== 0) {
            id += idDelta;
            let pos = 0;
            let posDelta;
            while ((posDelta = buffer.readUnsignedSmart()) !== 0) {
                pos += posDelta - 1;
                const x = ((pos >> 6) & 63) - sourceChunkX;
                const y = (pos & 63) - sourceChunkY;
                const attributes = buffer.readUnsignedByte();
                if ((pos >> 12) !== sourcePlane || x < 0 || x >= CHUNK_SIZE || y < 0 || y >= CHUNK_SIZE) continue;
                const orientation = attributes & 3;
                const { sizeX, sizeY } = this.locTypeLoader.load(id);
                const sceneX = chunkSceneX + rotateObjectChunkX(x, y, rotation, sizeX, sizeY, orientation);
                const sceneY = chunkSceneY + rotateObjectChunkY(x, y, rotation, sizeX, sizeY, orientation);
                if (sceneX <= 0 || sceneX >= scene.sizeX - 1 || sceneY <= 0 || sceneY >= scene.sizeY - 1) continue;
                const collisionLevel = scene.tileRenderFlags[1][sceneX][sceneY] & 2 ? targetPlane - 1 : targetPlane;
                const shape = attributes >> 2, targetRotation = (orientation + rotation) & 3;
                if (overrides && isLocSuppressed(overrides, id, sceneX, sceneY, collisionLevel,
                    shape, targetRotation, true)) continue;
                signal?.throwIfAborted();
                const seqId = overrides && getLocAnimationOverride(overrides, id, sceneX, sceneY, collisionLevel,
                    shape, targetRotation);
                await this.addLoc(scene, targetPlane, sceneX, sceneY, id, shape, targetRotation, collisionLevel,
                    seqId, seqId === undefined ? undefined : false, targetPlane, locUpdate === "door");
            }
        }
    }

    async addLoc(scene, level, x, y, id, type, rotation, collisionLevel, seqOverride, seqRandomStartOverride, heightLevel = level, entitiesOnly = false) {
        const locType = this.locTypeLoader.load(id);
        if (!locType) return;
        this.addLocCollision(scene.collisionMaps[collisionLevel], locType, x, y, type, rotation);
        const sizeX = rotation & 1 ? locType.sizeY : locType.sizeX;
        const sizeY = rotation & 1 ? locType.sizeX : locType.sizeY;
        const fitsX = x + sizeX <= scene.sizeX;
        const fitsY = y + sizeY <= scene.sizeY;
        const startX = fitsX ? x + (sizeX >> 1) : x;
        const endX = fitsX ? x + ((sizeX + 1) >> 1) : x + 1;
        const startY = fitsY ? y + (sizeY >> 1) : y;
        const endY = fitsY ? y + ((sizeY + 1) >> 1) : y + 1;
        const heights = scene.tileHeights[heightLevel];
        const centerHeight = (heights[startX][startY] + heights[endX][startY] +
            heights[startX][endY] + heights[endX][endY]) >> 2;

        // Keep both model requests for paired walls and diagonal decorations in draw order.
        const modelType = locModelShape(type);
        const rotations = sceneryOrientations(type, rotation);
        const seqId = seqOverride ?? locType.seqId ?? -1;
        const seqRandomStart = seqRandomStartOverride ?? locType.seqRandomStart ?? true;
        const isEntity = entitiesOnly || seqId !== -1 || preparedLocSequence(id, type) !== undefined ||
            locType.transforms !== undefined;
        const models = [];
        const entityX = (x << 7) + (sizeX << 6), entityZ = (y << 7) + (sizeY << 6);
        for (const modelRotation of rotations) {
            if (isEntity) {
                models.push(new LocEntity(id, modelType, modelRotation, heightLevel, x, y,
                    seqId, seqRandomStart, seqOverride, seqRandomStartOverride));
                continue;
            }
            const part = { type: modelType, rotation: modelRotation };
            if (locType.models?.[modelType]?.length) {
                const key = (id * 64 + modelType) * 8 + modelRotation;
                const model = await this.locModelLoader.getModel(locType.id === id ? locType : {...locType, id}, modelType, modelRotation, {
                    heightMap: heights, heightMapAbove: scene.tileHeights[heightLevel + 1],
                    entityX, entityY: centerHeight, entityZ,
                });
                if (!model) scene.missingModel = true;
                if (model) {
                    part.modelKey = locType.mergeNormals || model.contourVerticesY ? -(scene.staticModels.size + 1) : key;
                    scene.staticModels.set(part.modelKey, model);
                }
            }
            models.push(part);
        }
        const placement = {
            id, level, x, y, type, rotation, collisionLevel, heightLevel, centerHeight, seqOverride,
            entityX, entityZ, sizeX, sizeY,
            models,
        };
        scene.locations.push(placement);
        return placement;
    }

    async loadInstanceRegionArchives(templateChunks, signal) {
        const archives = new Map();
        for (const regionId of deriveRegionsFromTemplates(templateChunks)) {
            signal?.throwIfAborted();
            const mapX = regionId >> 8, mapY = regionId & 255;
            const terrain = await this.mapFileLoader.getTerrainData(mapX, mapY);
            const loc = await this.mapFileLoader.getLocData(mapX, mapY);
            archives.set(regionId, {
                terrain,
                loc
            });
        }
        return archives;
    }
    decodeTerrainTile(scene, buffer, level, x, y, baseX, baseY, rotOffset) {
        if (scene.isWithinBounds(level, x, y)) {
            scene.tileRenderFlags[level][x][y] = 0;
            while (true) {
                const v = buffer.readUnsignedShort();
                if (v === 0) {
                    if (level === 0) {
                        const worldX = baseX + x + 932731;
                        const worldY = baseY + y + 556238;
                        scene.tileHeights[level][x][y] = -generateHeight(worldX, worldY) * Scene.UNITS_TILE_HEIGHT_BASIS;
                    } else {
                        scene.tileHeights[level][x][y] = scene.tileHeights[level - 1][x][y] - Scene.UNITS_LEVEL_HEIGHT;
                    }
                    break;
                }
                if (v === 1) {
                    let height = buffer.readUnsignedByte();
                    if (height === 1) {
                        height = 0;
                    }
                    if (level === 0) {
                        scene.tileHeights[0][x][y] = -height * Scene.UNITS_TILE_HEIGHT_BASIS;
                    } else {
                        scene.tileHeights[level][x][y] = scene.tileHeights[level - 1][x][y] - height * Scene.UNITS_TILE_HEIGHT_BASIS;
                    }
                    break;
                }
                if (v <= 49) {
                    scene.tileOverlays[level][x][y] = buffer.readShort();
                    scene.tileShapes[level][x][y] = (v - 2) / 4;
                    scene.tileRotations[level][x][y] = v - 2 + rotOffset & 3;
                } else if (v <= 81) {
                    scene.tileRenderFlags[level][x][y] = v - 49;
                } else {
                    scene.tileUnderlays[level][x][y] = v - 81;
                }
            }
        } else {
            while (true) {
                const v = buffer.readUnsignedShort();
                if (v === 0) {
                    break;
                }
                if (v === 1) {
                    buffer.readUnsignedByte();
                    break;
                }
                if (v <= 49) {
                    buffer.readUnsignedShort();
                }
            }
        }
    }
    indexTerrainRows(scene, data) {
        const offsets = new Uint32Array(Scene.MAX_LEVELS * Scene.MAP_SQUARE_SIZE ** 2 / CHUNK_SIZE);
        const buffer = new ByteBuffer(data);
        for (let row = 0; row < offsets.length; row++) {
            offsets[row] = buffer.offset;
            for (let tile = 0; tile < CHUNK_SIZE; tile++) {
                this.decodeTerrainTile(scene, buffer, -1, -1, -1, 0, 0, 0);
            }
        }
        return offsets;
    }
    decodeInstanceTerrainChunk(scene, regionMapData, targetPlane, chunkSceneX, chunkSceneY, sourcePlane, sourceChunkX, sourceChunkY, rotation, noiseXOffset, noiseYOffset, rowOffsets) {
        const buffer = new ByteBuffer(regionMapData);
        for (let x = sourceChunkX; x < sourceChunkX + CHUNK_SIZE; x++) {
            const sourceTile = (sourcePlane * Scene.MAP_SQUARE_SIZE + x) * Scene.MAP_SQUARE_SIZE + sourceChunkY;
            buffer.offset = rowOffsets[sourceTile / CHUNK_SIZE];
            for (let y = sourceChunkY; y < sourceChunkY + CHUNK_SIZE; y++) {
                const localX = x & 7;
                const localY = y & 7;
                const destX = chunkSceneX + rotateChunkX(localX, localY, rotation);
                const destY = chunkSceneY + rotateChunkY(localX, localY, rotation);
                const noiseX = chunkSceneX + localX + noiseXOffset;
                const noiseY = chunkSceneY + localY + noiseYOffset;
                this.decodeTerrainTile(scene, buffer, targetPlane, destX, destY, noiseX - destX, noiseY - destY, rotation);
            }
        }
    }
    clearTerrainChunk(scene, level, chunkSceneX, chunkSceneY) {
        for (let lx = 0; lx < CHUNK_SIZE; lx++) {
            for (let ly = 0; ly < CHUNK_SIZE; ly++) {
                const x = lx + chunkSceneX;
                const y = ly + chunkSceneY;
                if (x >= 0 && x < scene.sizeX && y >= 0 && y < scene.sizeY) {
                    scene.tileHeights[level][x][y] = 0;
                }
            }
        }
        if (chunkSceneX > 0) {
            for (let ly = 1; ly < CHUNK_SIZE; ly++) {
                const x = chunkSceneX;
                const y = ly + chunkSceneY;
                if (x < scene.sizeX && y >= 0 && y < scene.sizeY) {
                    scene.tileHeights[level][x][y] = scene.tileHeights[level][x - 1][y];
                }
            }
        }
        if (chunkSceneY > 0) {
            for (let lx = 1; lx < CHUNK_SIZE; lx++) {
                const x = lx + chunkSceneX;
                const y = chunkSceneY;
                if (x >= 0 && x < scene.sizeX && y < scene.sizeY) {
                    scene.tileHeights[level][x][y] = scene.tileHeights[level][x][y - 1];
                }
            }
        }
        if (chunkSceneX > 0 && chunkSceneY >= 0 && chunkSceneX < scene.sizeX && chunkSceneY < scene.sizeY) {
            if (chunkSceneX > 0 && scene.tileHeights[level][chunkSceneX - 1][chunkSceneY] !== 0) {
                scene.tileHeights[level][chunkSceneX][chunkSceneY] = scene.tileHeights[level][chunkSceneX - 1][chunkSceneY];
            } else if (chunkSceneY > 0 && scene.tileHeights[level][chunkSceneX][chunkSceneY - 1] !== 0) {
                scene.tileHeights[level][chunkSceneX][chunkSceneY] = scene.tileHeights[level][chunkSceneX][chunkSceneY - 1];
            } else if (chunkSceneX > 0 && chunkSceneY > 0 && scene.tileHeights[level][chunkSceneX - 1][chunkSceneY - 1] !== 0) {
                scene.tileHeights[level][chunkSceneX][chunkSceneY] = scene.tileHeights[level][chunkSceneX - 1][chunkSceneY - 1];
            }
        }
    }
    fillMissingTerrain(scene, startSceneX, startSceneY, width, height) {
        for (let sceneY = startSceneY; sceneY <= startSceneY + height; sceneY++) {
            for (let sceneX = startSceneX; sceneX <= width + startSceneX; sceneX++) {
                if (sceneX >= 0 && sceneX < scene.sizeX && sceneY >= 0 && sceneY < scene.sizeY) {
                    scene.tileLightOcclusions[0][sceneX][sceneY] = 127;
                    if (sceneX === startSceneX && sceneX > 0) {
                        scene.tileHeights[0][sceneX][sceneY] = scene.tileHeights[0][sceneX - 1][sceneY];
                    }
                    if (sceneX === width + startSceneX && sceneX < scene.sizeX - 1) {
                        scene.tileHeights[0][sceneX][sceneY] = scene.tileHeights[0][sceneX + 1][sceneY];
                    }
                    if (sceneY === startSceneY && sceneY > 0) {
                        scene.tileHeights[0][sceneX][sceneY] = scene.tileHeights[0][sceneX][sceneY - 1];
                    }
                    if (sceneY === startSceneY + height && sceneY < scene.sizeY - 1) {
                        scene.tileHeights[0][sceneX][sceneY] = scene.tileHeights[0][sceneX][sceneY + 1];
                    }
                }
            }
        }
    }
}
