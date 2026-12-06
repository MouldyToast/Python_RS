import { Scene } from "./Scene.js";
import { ByteBuffer } from "../io/ByteBuffer.js";
import { generateHeight } from "../util/HeightCalc.js";
import { CHUNK_SIZE, INSTANCE_CHUNK_COUNT, INSTANCE_SIZE, PLANE_COUNT, deriveRegionsFromTemplates, unpackTemplateChunk, rotateChunkX, rotateChunkY } from "../../common/instance/InstanceTypes.js";
export class SceneBuilder {
    constructor(mapFileLoader) {
        this.mapFileLoader = mapFileLoader;
    }
    async *buildInstanceSceneSteps(templateChunks, signal) {
        const archives = await this.loadInstanceRegionArchives(templateChunks, signal);
        const scene = new Scene(PLANE_COUNT, INSTANCE_SIZE, INSTANCE_SIZE);
        const terrainRowOffsets = new Map();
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
        return scene;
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
