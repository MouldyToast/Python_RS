/*
BSD 2-Clause License

Copyright (c) 2022-2026, dennisdev, xrsps
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

* Redistributions of source code must retain the above copyright notice, this
  list of conditions and the following disclaimer.

* Redistributions in binary form must reproduce the above copyright notice,
  this list of conditions and the following disclaimer in the documentation
  and/or other materials provided with the distribution.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
*/
// World-map region raster from pinned TSPS WorldMapArchiveRenderer.
import { GroupCache } from "../cache/CacheIndex.js";
import { ByteBuffer } from "../io/ByteBuffer.js";
import { OverlayFloorType } from "../config/floortype/OverlayFloorType.js";
import { adjustHslLight, buildPalette } from "../util/ColorUtil.js";
import { WORLD_MAP_GROUP, compositeMapFileFor } from "./WorldMapArea.js";
import { decodeRgbPng } from "./decodeRgbPng.js";

const WORLD_MAP_DATA0 = 0;
const WORLD_MAP_DATA1 = 1;
const TILE_COUNT = 64;
const TILE_AREA = TILE_COUNT * TILE_COUNT;
const WALL_LINE_DARK = 0xcc0000;
const WALL_LINE_LIGHT = 0xcccccc;

function geographyRef(record, areaId) {
    // Since rev 241 both indexes use the destination region as group and the area as file.
    record.groupId = (record.regionX << 8) | record.regionY;
    record.fileId = areaId;
    return record;
}

function getTileIndex(tileX, tileY) {
    return (tileX & 63) << 6 | tileY & 63;
}
function readWorldMapData0(buffer, areaId) {
    const marker = buffer.readUnsignedByte();
    if (marker !== WORLD_MAP_DATA0) {
        throw new Error(`Invalid world map data0 marker ${marker}`);
    }
    const record = {
        kind: 0,
        minPlane: buffer.readUnsignedByte(),
        planes: buffer.readUnsignedByte(),
        regionXLow: buffer.readUnsignedShort(),
        regionYLow: buffer.readUnsignedShort(),
        regionX: buffer.readUnsignedShort(),
        regionY: buffer.readUnsignedShort()
    };
    return geographyRef(record, areaId);
}
function readWorldMapData1(buffer, areaId) {
    const marker = buffer.readUnsignedByte();
    if (marker !== WORLD_MAP_DATA1) {
        throw new Error(`Invalid world map data1 marker ${marker}`);
    }
    const record = {
        kind: 1,
        minPlane: buffer.readUnsignedByte(),
        planes: buffer.readUnsignedByte(),
        regionXLow: buffer.readUnsignedShort(),
        regionYLow: buffer.readUnsignedShort(),
        chunkXLow: buffer.readUnsignedByte(),
        chunkYLow: buffer.readUnsignedByte(),
        regionX: buffer.readUnsignedShort(),
        regionY: buffer.readUnsignedShort(),
        chunkX: buffer.readUnsignedByte(),
        chunkY: buffer.readUnsignedByte()
    };
    return geographyRef(record, areaId);
}
function readCompositeMap(bytes, areaId) {
    const buffer = new ByteBuffer(bytes);
    const data0 = Array.from({length: buffer.readUnsignedShort()}, () => readWorldMapData0(buffer, areaId));
    const data1 = Array.from({length: buffer.readUnsignedShort()}, () => readWorldMapData1(buffer, areaId));
    const iconCount = buffer.readUnsignedShort();
    for (let i = 0; i < iconCount; i++) {
        buffer.readBigSmart();
        buffer.readInt();
        buffer.readUnsignedByte();
    }
    if (buffer.offset !== bytes.length) throw new Error("World map composite map: format mismatch");
    return {
        data0,
        data1
    };
}
function createWorldMapDataArrays(data) {
    const planes = Math.max(1, Math.min(data.planes | 0, 4));
    data.planes = planes;
    data.floorUnderlayIds = new Uint16Array(TILE_AREA);
    data.floorOverlayIds = Array.from({length: planes}, () => new Uint16Array(TILE_AREA));
    data.overlayShapes = Array.from({length: planes}, () => new Uint8Array(TILE_AREA));
    data.overlayRotations = Array.from({length: planes}, () => new Uint8Array(TILE_AREA));
    data.decorations = Array.from({length: planes}, () => new Array(TILE_AREA));
}
function readTile(data, tileX, tileY, buffer) {
    const flags = buffer.readUnsignedByte();
    if (flags === 0) return;
    if ((flags & 1) !== 0) {
        readSimpleTile(data, tileX, tileY, buffer, flags);
    } else {
        readComplexTile(data, tileX, tileY, buffer, flags);
    }
}
function readSimpleTile(data, tileX, tileY, buffer, flags) {
    const index = getTileIndex(tileX, tileY);
    if ((flags & 2) !== 0) {
        data.floorOverlayIds[0][index] = buffer.readUnsignedShort();
    }
    data.floorUnderlayIds[index] = buffer.readUnsignedShort();
}
function readComplexTile(data, tileX, tileY, buffer, flags) {
    const index = getTileIndex(tileX, tileY);
    const planesToRead = ((flags & 24) >> 3) + 1;
    const hasOverlays = (flags & 2) !== 0;
    const hasDecorations = (flags & 4) !== 0;
    data.floorUnderlayIds[index] = buffer.readUnsignedShort();
    if (hasOverlays) {
        const overlayCount = buffer.readUnsignedByte();
        for (let plane = 0; plane < overlayCount; plane++) {
            const overlayId = buffer.readUnsignedShort();
            if (overlayId !== 0) {
                const overlayInfo = buffer.readUnsignedByte();
                if (plane < data.planes) {
                    data.floorOverlayIds[plane][index] = overlayId;
                    data.overlayShapes[plane][index] = overlayInfo >> 2;
                    data.overlayRotations[plane][index] = overlayInfo & 3;
                }
            }
        }
    }
    if (hasDecorations) {
        const limitedPlanes = Math.min(planesToRead, data.planes);
        for (let plane = 0; plane < planesToRead; plane++) {
            const decorationCount = buffer.readUnsignedByte();
            if (decorationCount === 0) continue;
            const decorations = [];
            for (let i = 0; i < decorationCount; i++) {
                const objectDefinitionId = buffer.readInt();
                const decorationInfo = buffer.readUnsignedByte();
                decorations.push({
                    objectDefinitionId,
                    decoration: decorationInfo >> 2,
                    rotation: decorationInfo & 3
                });
            }
            if (plane < limitedPlanes) {
                data.decorations[plane][index] = decorations;
            }
        }
    }
}
function decodeHeaderlessGeography(data, bytes) {
    const buffer = new ByteBuffer(bytes);
    createWorldMapDataArrays(data);
    for (let tileX = 0; tileX < TILE_COUNT; tileX++) {
        for (let tileY = 0; tileY < TILE_COUNT; tileY++) {
            readTile(data, tileX, tileY, buffer);
        }
    }
    if (buffer.offset !== bytes.length) {
        throw new Error(`World map geography ${data.regionX},${data.regionY}: ${bytes.length - buffer.offset} bytes left`);
    }
}
function decodeHeaderlessChunkRegion(entries, bytes) {
    const buffer = new ByteBuffer(bytes);
    for (const entry of entries) {
        createWorldMapDataArrays(entry);
        for (let x = 0; x < 8; x++) {
            for (let y = 0; y < 8; y++) {
                readTile(entry, entry.chunkX * 8 + x, entry.chunkY * 8 + y, buffer);
            }
        }
    }
    if (buffer.offset !== bytes.length) {
        throw new Error(`World map geography ${entries[0]?.regionX},${entries[0]?.regionY}: format mismatch`);
    }
}
class WorldMapScaleHandler {
    pixelsPerTile;
    tileTemplates = Array.from({length: 8}, () => new Array(4));
    constructor(pixelsPerTile) {
        this.pixelsPerTile = pixelsPerTile;
        this.initTemplates();
    }
    getTemplate(shape, rotation) {
        const originalShape = shape | 0;
        if (shape === 9) rotation = rotation + 1 & 3;
        if (shape === 10 || shape === 11) rotation = rotation + 3 & 3;
        if (originalShape === 9 || originalShape === 10) shape = 1;
        else if (originalShape === 11) shape = 8;
        if (shape < 1 || shape > 8) return undefined;
        return this.tileTemplates[shape - 1][rotation & 3];
    }
    make(fill) {
        const template = new Int8Array(this.pixelsPerTile * this.pixelsPerTile);
        let index = 0;
        for (let row = 0; row < this.pixelsPerTile; row++) {
            for (let col = 0; col < this.pixelsPerTile; col++) {
                if (fill(row, col)) template[index] = -1;
                index++;
            }
        }
        return template;
    }
    makeWithOrder(rows, cols, fill) {
        const template = new Int8Array(this.pixelsPerTile * this.pixelsPerTile);
        let index = 0;
        for (const row of rows) {
            for (const col of cols) {
                if (fill(row, col)) template[index] = -1;
                index++;
            }
        }
        return template;
    }
    initTemplates() {
        const n = this.pixelsPerTile;
        const asc = Array.from({length: n}, (_, i) => i);
        const desc = Array.from({length: n}, (_, i) => n - 1 - i);
        this.tileTemplates[0][0] = this.make((row, col) => col <= row);
        this.tileTemplates[0][1] = this.makeWithOrder(desc, asc, (row, col) => col <= row);
        this.tileTemplates[0][2] = this.make((row, col) => col >= row);
        this.tileTemplates[0][3] = this.makeWithOrder(desc, asc, (row, col) => col >= row);
        this.tileTemplates[1][0] = this.makeWithOrder(desc, asc, (row, col) => col <= row >> 1);
        this.tileTemplates[1][1] = this.make((row, col) => col >= row << 1);
        this.tileTemplates[1][2] = this.makeWithOrder(asc, desc, (row, col) => col <= row >> 1);
        this.tileTemplates[1][3] = this.makeWithOrder(desc, desc, (row, col) => col >= row << 1);
        this.tileTemplates[2][0] = this.makeWithOrder(desc, desc, (row, col) => col <= row >> 1);
        this.tileTemplates[2][1] = this.makeWithOrder(desc, asc, (row, col) => col >= row << 1);
        this.tileTemplates[2][2] = this.make((row, col) => col <= row >> 1);
        this.tileTemplates[2][3] = this.makeWithOrder(asc, desc, (row, col) => col >= row << 1);
        this.tileTemplates[3][0] = this.makeWithOrder(desc, asc, (row, col) => col >= row >> 1);
        this.tileTemplates[3][1] = this.make((row, col) => col <= row << 1);
        this.tileTemplates[3][2] = this.makeWithOrder(asc, desc, (row, col) => col >= row >> 1);
        this.tileTemplates[3][3] = this.makeWithOrder(desc, desc, (row, col) => col <= row << 1);
        this.tileTemplates[4][0] = this.makeWithOrder(desc, desc, (row, col) => col >= row >> 1);
        this.tileTemplates[4][1] = this.makeWithOrder(desc, asc, (row, col) => col <= row << 1);
        this.tileTemplates[4][2] = this.make((row, col) => col >= row >> 1);
        this.tileTemplates[4][3] = this.makeWithOrder(asc, desc, (row, col) => col <= row << 1);
        this.tileTemplates[5][0] = this.make((_row, col) => col <= (n / 2 | 0));
        this.tileTemplates[5][1] = this.make((row) => row <= (n / 2 | 0));
        this.tileTemplates[5][2] = this.make((_row, col) => col >= (n / 2 | 0));
        this.tileTemplates[5][3] = this.make((row) => row >= (n / 2 | 0));
        this.tileTemplates[6][0] = this.make((row, col) => col <= row - (n / 2 | 0));
        this.tileTemplates[6][1] = this.makeWithOrder(desc, asc, (row, col) => col <= row - (n / 2 | 0));
        this.tileTemplates[6][2] = this.makeWithOrder(desc, desc, (row, col) => col <= row - (n / 2 | 0));
        this.tileTemplates[6][3] = this.makeWithOrder(asc, desc, (row, col) => col <= row - (n / 2 | 0));
        this.tileTemplates[7][0] = this.make((row, col) => col >= row - (n / 2 | 0));
        this.tileTemplates[7][1] = this.makeWithOrder(desc, asc, (row, col) => col >= row - (n / 2 | 0));
        this.tileTemplates[7][2] = this.makeWithOrder(desc, desc, (row, col) => col >= row - (n / 2 | 0));
        this.tileTemplates[7][3] = this.makeWithOrder(asc, desc, (row, col) => col >= row - (n / 2 | 0));
    }
}
export class WorldMapArchiveRenderer {
    constructor(options) {
        this.options = options;
        this.scaleHandlers = new Map();
        this.decodedRegions = new Map();
        this.decodedRegionBytes = 0;
        this.areaCache = new GroupCache(async (areaId) => {
            const archive = await options.worldMapIndex.getArchive(WORLD_MAP_GROUP.compositemap);
            const file = compositeMapFileFor(archive, {
                id: areaId
            });
            return file && readCompositeMap(file.data, areaId);
        }, 2);
        this.groundSpriteCache = new GroupCache((key) => {
            const [groupId, fileId] = key.split("/").map(Number);
            return this.loadGroundColors(groupId, fileId);
        }, 32);
    }
    async loadTile(area, mapX, mapY, pixelsPerTile, signal) {
        const areaData = await this.areaCache.get(area.id);
        if (!areaData || signal.aborted) return;
        const data0 = areaData.data0.find((entry) => entry.regionX === mapX && entry.regionY === mapY);
        const data1 = data0 ? [] : areaData.data1.filter((entry) => entry.regionX === mapX && entry.regionY === mapY);
        const source = data0 ?? data1[0];
        if (!source) return;
        const [archive, groundColors] = await Promise.all([
            this.options.geographyIndex.getArchive(source.groupId),
            this.groundSpriteCache.get(`${source.groupId}/${source.fileId}`)
        ]);
        const geography = archive?.get(source.fileId);
        if (!geography || !groundColors || signal.aborted) return;
        this.materials ??= this.loadMaterials().catch((error) => {
            this.materials = undefined;
            throw error;
        });
        await this.materials;
        await this.options.beforeRaster(signal);
        if (signal.aborted) return;
        const scale = Math.max(1, Math.min(8, Math.ceil(pixelsPerTile || 1)));
        let scaleHandler = this.scaleHandlers.get(scale);
        if (!scaleHandler) {
            scaleHandler = new WorldMapScaleHandler(scale);
            this.scaleHandlers.set(scale, scaleHandler);
        }
        const width = scale * TILE_COUNT;
        const pixels = new Int32Array(width * width);
        const {entries, icons} = this.loadGeography(source, data0, data1, geography);
        if (data0) this.drawMapData0(pixels, width, entries[0], scaleHandler, groundColors, area.backgroundColor);
        else this.drawMapData1(pixels, width, entries, scaleHandler, groundColors, area.backgroundColor);
        return {pixels: this.convertRgbToRgba(pixels), width, height: width, icons};
    }

    loadGeography(source, data0, data1, geography) {
        const key = `${source.groupId}/${source.fileId}`;
        const cached = this.decodedRegions.get(key);
        if (cached) {
            this.decodedRegions.delete(key);
            this.decodedRegions.set(key, cached);
            return cached;
        }
        const entries = data0 ? [{...data0}] : data1.map(entry => ({...entry}));
        if (data0) decodeHeaderlessGeography(entries[0], geography);
        else decodeHeaderlessChunkRegion(entries, geography);
        const icons = [];
        let bytes = 0;
        for (const data of entries) {
            if (data.kind === 0) this.buildIcons(icons, data, 0, 0, 64, 64);
            else this.buildIcons(icons, data, data.chunkX * 8, data.chunkY * 8, 8, 8);
            bytes += data.floorUnderlayIds.byteLength;
            for (const arrays of [data.floorOverlayIds, data.overlayShapes, data.overlayRotations]) {
                for (const values of arrays) bytes += values.byteLength;
            }
            for (const plane of data.decorations) {
                bytes += plane.length * 8;
                for (const row of plane) if (row) bytes += 32 + row.length * 48;
            }
        }
        const decoded = {entries, icons, bytes};
        this.decodedRegions.set(key, decoded);
        this.decodedRegionBytes += bytes;
        for (const [id, region] of this.decodedRegions) {
            if (this.decodedRegions.size <= 16 && this.decodedRegionBytes <= 8 * 1024 * 1024) break;
            this.decodedRegions.delete(id);
            this.decodedRegionBytes -= region.bytes;
        }
        return decoded;
    }

    buildIcons(icons, data, startX, startY, width, height) {
        for (let tileX = startX; tileX < startX + width; tileX++) {
            tileLoop: for (let tileY = startY; tileY < startY + height; tileY++) {
                const index = getTileIndex(tileX, tileY);
                for (let plane = 0; plane < data.planes; plane++) {
                    for (const decoration of data.decorations[plane][index] ?? []) {
                        const elementId = this.resolveMapIconId(this.options.locTypeLoader.load(decoration.objectDefinitionId));
                        if (elementId === -1) continue;
                        const icon = this.createLocIcon(data, elementId, plane, tileX, tileY);
                        if (icon) icons.push(icon);
                        continue tileLoop;
                    }
                }
            }
        }
    }

    resolveMapIconId(locType) {
        if (!locType) return -1;
        if (!locType.transforms) return locType.mapFunctionId;
        const {varManager, locTypeLoader} = this.options;
        const transformed = varManager && locType.transform(varManager, locTypeLoader);
        if (transformed && transformed.mapFunctionId !== -1) return transformed.mapFunctionId;
        for (const transformId of locType.transforms) {
            if (transformId === -1) continue;
            const candidate = locTypeLoader.load(transformId);
            if (candidate && candidate.mapFunctionId !== -1) return candidate.mapFunctionId;
        }
        return -1;
    }

    createLocIcon(data, elementId, plane, tileX, tileY) {
        const metadata = this.options.mapElementTypeLoader?.load(elementId);
        if (metadata?.worldMapVisible === false) return;
        return {
            localX: tileX & 63,
            localY: tileY & 63,
            elementId,
            category: metadata?.category ?? -1,
            spriteId: metadata?.spriteId ?? -1,
            worldMapVisible: metadata?.worldMapVisible,
            name: metadata?.name,
            textColor: metadata?.textColor,
            textSize: metadata?.textSize,
            horizontalAlignment: metadata?.horizontalAlignment,
            verticalAlignment: metadata?.verticalAlignment,
            sourcePlane: plane + data.minPlane,
            sourceX: data.regionXLow * 64 + tileX + (data.chunkXLow ?? 0) * 8,
            sourceY: data.regionYLow * 64 + tileY + (data.chunkYLow ?? 0) * 8,
            displayPlane: plane,
            displayX: data.regionX * 64 + tileX,
            displayY: data.regionY * 64 + tileY,
        };
    }

    async loadMaterials() {
        const { locTypeLoader, floorMaterialsLoader, textureLoader, loadMapScenes } = this.options;
        const [, { overlays, secondaryColors }, mapScenes] = await Promise.all([
            locTypeLoader.init(),
            floorMaterialsLoader.get(0),
            loadMapScenes(),
            this.options.mapElementTypeLoader?.init(),
        ]);
        this.mapScenes = mapScenes ?? [];
        const palette = buildPalette(0.8, 0, 512);
        const colors = await Promise.all(Object.entries(overlays).map(async ([id, [primary, texture]]) => {
            const secondary = secondaryColors[id];
            if (secondary === undefined && texture === null && primary === null) return [id, undefined];
            const hsl = secondary === undefined && texture !== null
                ? await textureLoader.getAverageHsl(texture)
                : OverlayFloorType.packedHsl(secondary ?? primary);
            if (hsl === -2) return [id, undefined];
            return [id, palette[hsl === -1 ? 96 : adjustHslLight(hsl, 96)]];
        }));
        this.overlayColors = Object.fromEntries(colors);
    }
    getFloorOverlayColor(id, backgroundColor) {
        return this.overlayColors[id] ?? backgroundColor;
    }
    async loadGroundColors(groupId, fileId) {
        const archive = await this.options.groundIndex.getArchive(groupId);
        const bytes = archive?.get(fileId) ?? archive?.get(0) ?? archive?.values().next().value;
        if (!bytes) return;
        const png = await decodeRgbPng(bytes);
        if (!png || png.width !== TILE_COUNT || png.height !== TILE_COUNT) {
            throw new Error(`Invalid world map ground sprite ${groupId}/${fileId}`);
        }
        return png.rgb;
    }
    drawMapData0(pixels, width, data, scaleHandler, groundColors, backgroundColor) {
        for (let tileX = 0; tileX < 64; tileX++) {
            for (let tileY = 0; tileY < 64; tileY++) {
                this.drawTileGround(pixels, width, tileX, tileY, data, scaleHandler, groundColors, backgroundColor);
                this.drawTileOverlays(pixels, width, tileX, tileY, data, scaleHandler, backgroundColor);
            }
        }
        for (let tileX = 0; tileX < 64; tileX++) {
            for (let tileY = 0; tileY < 64; tileY++) {
                this.drawTileDecorations(pixels, width, tileX, tileY, data);
            }
        }
    }
    drawMapData1(pixels, width, dataList, scaleHandler, groundColors, backgroundColor) {
        for (const data of dataList) {
            for (let tileX = data.chunkX * 8; tileX < data.chunkX * 8 + 8; tileX++) {
                for (let tileY = data.chunkY * 8; tileY < data.chunkY * 8 + 8; tileY++) {
                    this.drawTileGround(pixels, width, tileX, tileY, data, scaleHandler, groundColors, backgroundColor);
                    this.drawTileOverlays(pixels, width, tileX, tileY, data, scaleHandler, backgroundColor);
                }
            }
        }
        for (const data of dataList) {
            for (let tileX = data.chunkX * 8; tileX < data.chunkX * 8 + 8; tileX++) {
                for (let tileY = data.chunkY * 8; tileY < data.chunkY * 8 + 8; tileY++) {
                    this.drawTileDecorations(pixels, width, tileX, tileY, data);
                }
            }
        }
    }
    drawTileGround(pixels, width, tileX, tileY, data, scaleHandler, groundColors, backgroundColor) {
        const index = getTileIndex(tileX, tileY);
        const underlayId = (data.floorUnderlayIds?.[index] ?? 0) - 1;
        const overlayId = (data.floorOverlayIds?.[0]?.[index] ?? 0) - 1;
        const x = tileX * scaleHandler.pixelsPerTile;
        const y = (63 - tileY) * scaleHandler.pixelsPerTile;
        if (underlayId === -1 && overlayId === -1) {
            this.fillTile(pixels, width, x, y, scaleHandler.pixelsPerTile, backgroundColor);
            return;
        }
        const overlayColor = overlayId !== -1 ? this.getFloorOverlayColor(overlayId, backgroundColor) : 0xff00ff;
        const shape = data.overlayShapes?.[0]?.[index] ?? 0;
        if (overlayId > -1 && shape === 0) {
            this.fillTile(pixels, width, x, y, scaleHandler.pixelsPerTile, overlayColor);
            return;
        }
        const underlayColor = (data.floorUnderlayIds?.[index] ?? 0) === 0 ? backgroundColor : groundColors[tileY * 64 + tileX];
        if (overlayId === -1) {
            this.fillTile(pixels, width, x, y, scaleHandler.pixelsPerTile, underlayColor);
            return;
        }
        this.drawTemplateTile(pixels, width, x, y, scaleHandler.pixelsPerTile, underlayColor, overlayColor, scaleHandler.getTemplate(shape, data.overlayRotations?.[0]?.[index] ?? 0));
    }
    drawTileOverlays(pixels, width, tileX, tileY, data, scaleHandler, backgroundColor) {
        const index = getTileIndex(tileX, tileY);
        const x = tileX * scaleHandler.pixelsPerTile;
        const y = (63 - tileY) * scaleHandler.pixelsPerTile;
        for (let plane = 1; plane < data.planes; plane++) {
            const overlayId = (data.floorOverlayIds?.[plane]?.[index] ?? 0) - 1;
            if (overlayId <= -1) continue;
            const overlayColor = this.getFloorOverlayColor(overlayId, backgroundColor);
            const shape = data.overlayShapes?.[plane]?.[index] ?? 0;
            if (shape === 0) {
                this.fillTile(pixels, width, x, y, scaleHandler.pixelsPerTile, overlayColor);
            } else {
                this.drawTemplateTile(pixels, width, x, y, scaleHandler.pixelsPerTile, undefined, overlayColor, scaleHandler.getTemplate(shape, data.overlayRotations?.[plane]?.[index] ?? 0));
            }
        }
    }
    drawTileDecorations(pixels, width, tileX, tileY, data) {
        this.drawMapSceneLines(pixels, width, tileX, tileY, data);
        this.drawMapScene(pixels, width, tileX, tileY, data);
    }
    drawMapSceneLines(pixels, width, tileX, tileY, data) {
        const index = getTileIndex(tileX, tileY);
        for (let plane = 0; plane < data.planes; plane++) {
            const decorations = data.decorations?.[plane]?.[index];
            if (!decorations || decorations.length === 0) continue;
            for (const decoration of decorations) {
                if (!(decoration.decoration >= 0 && decoration.decoration <= 3 || decoration.decoration === 9)) {
                    continue;
                }
                const locType = this.options.locTypeLoader.load(decoration.objectDefinitionId);
                if (!locType) continue;
                const color = locType.isInteractive !== 0 ? WALL_LINE_DARK : WALL_LINE_LIGHT;
                if (decoration.decoration === 0) {
                    this.drawWallLine(pixels, width, tileX, tileY, decoration.rotation, color);
                } else if (decoration.decoration === 2) {
                    this.drawWallLine(pixels, width, tileX, tileY, decoration.rotation, WALL_LINE_LIGHT);
                    this.drawWallLine(pixels, width, tileX, tileY, decoration.rotation + 1, color);
                } else if (decoration.decoration === 3) {
                    this.drawCornerPoint(pixels, width, tileX, tileY, decoration.rotation, color);
                } else if (decoration.decoration === 9) {
                    this.drawDiagonalLine(pixels, width, tileX, tileY, decoration.rotation, color);
                }
            }
        }
    }
    drawMapScene(pixels, width, tileX, tileY, data) {
        const index = getTileIndex(tileX, tileY);
        for (let plane = 0; plane < data.planes; plane++) {
            const decorations = data.decorations?.[plane]?.[index];
            if (!decorations || decorations.length === 0) continue;
            for (const decoration of decorations) {
                if (!(decoration.decoration >= 10 && decoration.decoration <= 11 || decoration.decoration === 22)) {
                    continue;
                }
                const locType = this.options.locTypeLoader.load(decoration.objectDefinitionId);
                if (!locType) continue;
                if (locType.mapSceneId === -1) continue;
                const sprite = this.mapScenes[locType.mapSceneId];
                if (!sprite) continue;
                const pixelsPerTile = Math.max(1, width / 64);
                const sizeTiles = decoration.rotation !== 1 && decoration.rotation !== 3 ? locType.sizeY : locType.sizeX;
                this.drawIndexedSpriteScaled(pixels, width, width, sprite, tileX * pixelsPerTile, (64 - sizeTiles - tileY) * pixelsPerTile, pixelsPerTile * 2, pixelsPerTile * 2);
            }
        }
    }
    drawWallLine(pixels, width, tileX, tileY, rotation, color) {
        const pixelsPerTile = Math.max(1, width / 64) | 0;
        const x = tileX * pixelsPerTile;
        const y = (63 - tileY) * pixelsPerTile;
        const normalized = rotation & 3;
        if (normalized === 0) {
            this.drawVerticalLine(pixels, width, x, y, pixelsPerTile, color);
        } else if (normalized === 1) {
            this.drawHorizontalLine(pixels, width, x, y, pixelsPerTile, color);
        } else if (normalized === 2) {
            this.drawVerticalLine(pixels, width, x + pixelsPerTile - 1, y, pixelsPerTile, color);
        } else {
            this.drawHorizontalLine(pixels, width, x, y + pixelsPerTile - 1, pixelsPerTile, color);
        }
    }
    drawCornerPoint(pixels, width, tileX, tileY, rotation, color) {
        const pixelsPerTile = Math.max(1, width / 64) | 0;
        const x = tileX * pixelsPerTile;
        const y = (63 - tileY) * pixelsPerTile;
        if ((rotation & 3) === 0) pixels[y * width + x] = color & 0xffffff;
        else if ((rotation & 3) === 1) pixels[y * width + x + pixelsPerTile - 1] = color & 0xffffff;
        else if ((rotation & 3) === 2) pixels[(y + pixelsPerTile - 1) * width + x + pixelsPerTile - 1] = color & 0xffffff;
        else pixels[(y + pixelsPerTile - 1) * width + x] = color & 0xffffff;
    }
    drawDiagonalLine(pixels, width, tileX, tileY, rotation, color) {
        const pixelsPerTile = Math.max(1, width / 64) | 0;
        const x = tileX * pixelsPerTile;
        const y = (63 - tileY) * pixelsPerTile;
        if ((rotation & 1) === 0) {
            for (let i = 0; i < pixelsPerTile; i++) {
                pixels[(y + pixelsPerTile - 1 - i) * width + x + i] = color & 0xffffff;
            }
        } else {
            for (let i = 0; i < pixelsPerTile; i++) {
                pixels[(y + i) * width + x + i] = color & 0xffffff;
            }
        }
    }
    drawVerticalLine(pixels, width, x, y, height, color) {
        const rgb = color & 0xffffff;
        for (let yy = 0; yy < height; yy++)pixels[(y + yy) * width + x] = rgb;
    }
    drawHorizontalLine(pixels, width, x, y, lineWidth, color) {
        const rgb = color & 0xffffff;
        const offset = y * width + x;
        for (let xx = 0; xx < lineWidth; xx++)pixels[offset + xx] = rgb;
    }
    fillTile(pixels, width, x, y, size, color) {
        const rgb = color & 0xffffff;
        for (let yy = 0; yy < size; yy++) {
            let offset = (y + yy) * width + x;
            for (let xx = 0; xx < size; xx++) {
                pixels[offset++] = rgb;
            }
        }
    }
    drawTemplateTile(pixels, width, x, y, size, underlayColor, overlayColor, template) {
        if (!template) {
            this.fillTile(pixels, width, x, y, size, overlayColor);
            return;
        }
        const overlayRgb = overlayColor & 0xffffff;
        let templateIndex = 0;
        if (underlayColor === undefined) {
            for (let yy = 0; yy < size; yy++) {
                let offset = (y + yy) * width + x;
                for (let xx = 0; xx < size; xx++, offset++) {
                    if (template[templateIndex++] !== 0) pixels[offset] = overlayRgb;
                }
            }
            return;
        }
        const underlayRgb = underlayColor & 0xffffff;
        for (let yy = 0; yy < size; yy++) {
            let offset = (y + yy) * width + x;
            for (let xx = 0; xx < size; xx++) {
                pixels[offset++] = template[templateIndex++] !== 0 ? overlayRgb : underlayRgb;
            }
        }
    }
    drawIndexedSpriteScaled(pixels, width, height, sprite, x, y, drawWidth, drawHeight) {
        const stepX = (sprite.width << 16) / drawWidth;
        const stepY = (sprite.height << 16) / drawHeight;
        let sourceXStart = 0;
        let sourceYStart = 0;
        if (sprite.x > 0) {
            const adjust = (stepX + (sprite.x << 16) - 1) / stepX | 0;
            x += adjust;
            sourceXStart += adjust * stepX - (sprite.x << 16);
        }
        if (sprite.y > 0) {
            const adjust = (stepY + (sprite.y << 16) - 1) / stepY | 0;
            y += adjust;
            sourceYStart += adjust * stepY - (sprite.y << 16);
        }
        if (sprite.frameWidth < sprite.width) {
            drawWidth = (stepX + ((sprite.frameWidth << 16) - sourceXStart) - 1) / stepX | 0;
        }
        if (sprite.frameHeight < sprite.height) {
            drawHeight = (stepY + ((sprite.frameHeight << 16) - sourceYStart) - 1) / stepY | 0;
        }
        const startX = Math.max(0, x | 0);
        const startY = Math.max(0, y | 0);
        const endX = Math.min(width, x + drawWidth | 0);
        const endY = Math.min(height, y + drawHeight | 0);
        for (let dstY = startY; dstY < endY; dstY++) {
            const srcY = sourceYStart + (dstY - y) * stepY >> 16 | 0;
            if (srcY < 0 || srcY >= sprite.frameHeight) continue;
            let dstOffset = dstY * width + startX;
            for (let dstX = startX; dstX < endX; dstX++) {
                const srcX = sourceXStart + (dstX - x) * stepX >> 16 | 0;
                if (srcX < 0 || srcX >= sprite.frameWidth) {
                    dstOffset++;
                    continue;
                }
                const srcIndex = (srcY * sprite.frameWidth + srcX) * 4;
                if (sprite.pixels[srcIndex + 3] !== 0) {
                    pixels[dstOffset] = sprite.pixels[srcIndex] << 16 | sprite.pixels[srcIndex + 1] << 8 | sprite.pixels[srcIndex + 2];
                }
                dstOffset++;
            }
        }
    }
    convertRgbToRgba(rgbPixels) {
        const pixels = new Uint8Array(rgbPixels.buffer, rgbPixels.byteOffset, rgbPixels.byteLength);
        let offset = 0;
        for (let i = 0; i < rgbPixels.length; i++) {
            const rgb = rgbPixels[i] & 0xffffff;
            pixels[offset++] = rgb >> 16 & 0xff;
            pixels[offset++] = rgb >> 8 & 0xff;
            pixels[offset++] = rgb & 0xff;
            pixels[offset++] = 0xff;
        }
        return pixels;
    }
}
