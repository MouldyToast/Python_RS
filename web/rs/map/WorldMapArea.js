import { ByteBuffer } from "../io/ByteBuffer.js";
export function getWorldMapZoomScale(zoomPercentage) {
    switch(zoomPercentage | 0){
        case 25:
            return 1;
        case 37:
            return 1.5;
        case 50:
            return 2;
        case 75:
            return 3;
        case 100:
            return 4;
        default:
            return 8;
    }
}
function normalizeWorldMapZoomPercentage(zoomPercentage) {
    switch(zoomPercentage | 0){
        case 25:
            return 25;
        case 37:
            return 37;
        case 50:
            return 50;
        case 75:
            return 75;
        case 100:
            return 100;
        default:
            return 200;
    }
}
export function packWorldMapCoord(coord) {
    return (coord.plane & 0x3) << 28 | (coord.x & 0x3fff) << 14 | coord.y & 0x3fff;
}
export function unpackWorldMapCoord(packed) {
    return {
        plane: packed >>> 28 & 0x3,
        x: packed >>> 14 & 0x3fff,
        y: packed & 0x3fff
    };
}
function readCoord(buffer) {
    return unpackWorldMapCoord(buffer.readInt());
}
function skipNullableLargeSmart(buffer) {
    buffer.readBigSmart();
}
function skipWorldMapData0(buffer, withRefs) {
    buffer.readUnsignedByte();
    buffer.readUnsignedByte();
    buffer.readUnsignedByte();
    buffer.readUnsignedShort();
    buffer.readUnsignedShort();
    buffer.readUnsignedShort();
    buffer.readUnsignedShort();
    if (withRefs) {
        skipNullableLargeSmart(buffer);
        skipNullableLargeSmart(buffer);
    }
}
function skipWorldMapData1(buffer, withRefs) {
    buffer.readUnsignedByte();
    buffer.readUnsignedByte();
    buffer.readUnsignedByte();
    buffer.readUnsignedShort();
    buffer.readUnsignedShort();
    buffer.readUnsignedByte();
    buffer.readUnsignedByte();
    buffer.readUnsignedShort();
    buffer.readUnsignedShort();
    buffer.readUnsignedByte();
    buffer.readUnsignedByte();
    if (withRefs) {
        skipNullableLargeSmart(buffer);
        skipNullableLargeSmart(buffer);
    }
}
function decodeCompositeMapIcons(data, includeHidden) {
    try {
        return decodeCompositeMapIconsAs(data, includeHidden, true);
    } catch  {
        return decodeCompositeMapIconsAs(data, includeHidden, false);
    }
}
function decodeCompositeMapIconsAs(data, includeHidden, withRefs) {
    const buffer = new ByteBuffer(data);
    const data0Count = buffer.readUnsignedShort();
    for(let i = 0; i < data0Count; i++){
        skipWorldMapData0(buffer, withRefs);
    }
    const data1Count = buffer.readUnsignedShort();
    for(let i = 0; i < data1Count; i++){
        skipWorldMapData1(buffer, withRefs);
    }
    const iconCount = buffer.readUnsignedShort();
    const icons = [];
    for(let i = 0; i < iconCount; i++){
        const element = buffer.readBigSmart();
        const coord = buffer.readInt();
        const hidden = buffer.readUnsignedByte() === 1;
        if (includeHidden || !hidden) {
            icons.push({
                element,
                category: -1,
                spriteId: -1,
                coord,
                displayCoord: coord
            });
        }
    }
    if (buffer.offset !== data.length) {
        throw new Error("World map composite map: format mismatch");
    }
    return icons;
}
class WorldMapSection0 {
    oldZ = 0;
    newZ = 0;
    oldX = 0;
    oldChunkXLow = 0;
    oldChunkXHigh = 0;
    oldY = 0;
    oldChunkYLow = 0;
    oldChunkYHigh = 0;
    newX = 0;
    newChunkXLow = 0;
    newChunkXHigh = 0;
    newY = 0;
    newChunkYLow = 0;
    newChunkYHigh = 0;
    read(buffer) {
        this.oldZ = buffer.readUnsignedByte();
        this.newZ = buffer.readUnsignedByte();
        this.oldX = buffer.readUnsignedShort();
        this.oldChunkXLow = buffer.readUnsignedByte();
        this.oldChunkXHigh = buffer.readUnsignedByte();
        this.oldY = buffer.readUnsignedShort();
        this.oldChunkYLow = buffer.readUnsignedByte();
        this.oldChunkYHigh = buffer.readUnsignedByte();
        this.newX = buffer.readUnsignedShort();
        this.newChunkXLow = buffer.readUnsignedByte();
        this.newChunkXHigh = buffer.readUnsignedByte();
        this.newY = buffer.readUnsignedShort();
        this.newChunkYLow = buffer.readUnsignedByte();
        this.newChunkYHigh = buffer.readUnsignedByte();
    }
    containsPosition(x, y) {
        return x >= (this.newX << 6) + (this.newChunkXLow << 3) && x <= (this.newX << 6) + (this.newChunkXHigh << 3) + 7 && y >= (this.newY << 6) + (this.newChunkYLow << 3) && y <= (this.newY << 6) + (this.newChunkYHigh << 3) + 7;
    }
    containsCoord(plane, x, y) {
        if (plane < this.oldZ || plane >= this.oldZ + this.newZ) return false;
        return x >= (this.oldX << 6) + (this.oldChunkXLow << 3) && x <= (this.oldX << 6) + (this.oldChunkXHigh << 3) + 7 && y >= (this.oldY << 6) + (this.oldChunkYLow << 3) && y <= (this.oldY << 6) + (this.oldChunkYHigh << 3) + 7;
    }
    coord(x, y) {
        if (!this.containsPosition(x, y)) return undefined;
        return {
            plane: this.oldZ,
            x: this.oldX * 64 - this.newX * 64 + (this.oldChunkXLow * 8 - this.newChunkXLow * 8) + x,
            y: this.oldY * 64 - this.newY * 64 + y + (this.oldChunkYLow * 8 - this.newChunkYLow * 8)
        };
    }
    position(plane, x, y) {
        if (!this.containsCoord(plane, x, y)) return undefined;
        return {
            x: this.newX * 64 - this.oldX * 64 + x + (this.newChunkXLow * 8 - this.oldChunkXLow * 8),
            y: y + (this.newY * 64 - this.oldY * 64) + (this.newChunkYLow * 8 - this.oldChunkYLow * 8)
        };
    }
    expandBounds(target) {
        target.regionLowX = Math.min(target.regionLowX, this.newX);
        target.regionHighX = Math.max(target.regionHighX, this.newX);
        target.regionLowY = Math.min(target.regionLowY, this.newY);
        target.regionHighY = Math.max(target.regionHighY, this.newY);
    }
}
class WorldMapSection1 {
    minPlane = 0;
    planes = 0;
    regionStartX = 0;
    regionStartY = 0;
    regionEndX = 0;
    regionEndY = 0;
    read(buffer) {
        this.minPlane = buffer.readUnsignedByte();
        this.planes = buffer.readUnsignedByte();
        this.regionStartX = buffer.readUnsignedShort();
        this.regionStartY = buffer.readUnsignedShort();
        this.regionEndX = buffer.readUnsignedShort();
        this.regionEndY = buffer.readUnsignedShort();
    }
    containsPosition(x, y) {
        return x >> 6 === this.regionEndX && y >> 6 === this.regionEndY;
    }
    containsCoord(plane, x, y) {
        return plane >= this.minPlane && plane < this.minPlane + this.planes && x >> 6 === this.regionStartX && y >> 6 === this.regionStartY;
    }
    coord(x, y) {
        if (!this.containsPosition(x, y)) return undefined;
        return {
            plane: this.minPlane,
            x: this.regionStartX * 64 - this.regionEndX * 64 + x,
            y: this.regionStartY * 64 - this.regionEndY * 64 + y
        };
    }
    position(plane, x, y) {
        if (!this.containsCoord(plane, x, y)) return undefined;
        return {
            x: this.regionEndX * 64 - this.regionStartX * 64 + x,
            y: y + (this.regionEndY * 64 - this.regionStartY * 64)
        };
    }
    expandBounds(target) {
        target.regionLowX = Math.min(target.regionLowX, this.regionEndX);
        target.regionHighX = Math.max(target.regionHighX, this.regionEndX);
        target.regionLowY = Math.min(target.regionLowY, this.regionEndY);
        target.regionHighY = Math.max(target.regionHighY, this.regionEndY);
    }
}
class WorldMapSection2 {
    minPlane = 0;
    planes = 0;
    regionStartX = 0;
    regionStartY = 0;
    regionEndX = 0;
    regionEndY = 0;
    regionLowX = 0;
    regionLowY = 0;
    regionHighX = 0;
    regionHighY = 0;
    read(buffer) {
        this.minPlane = buffer.readUnsignedByte();
        this.planes = buffer.readUnsignedByte();
        this.regionStartX = buffer.readUnsignedShort();
        this.regionStartY = buffer.readUnsignedShort();
        this.regionEndX = buffer.readUnsignedShort();
        this.regionEndY = buffer.readUnsignedShort();
        this.regionLowX = buffer.readUnsignedShort();
        this.regionLowY = buffer.readUnsignedShort();
        this.regionHighX = buffer.readUnsignedShort();
        this.regionHighY = buffer.readUnsignedShort();
    }
    containsPosition(x, y) {
        return x >> 6 >= this.regionLowX && x >> 6 <= this.regionHighX && y >> 6 >= this.regionLowY && y >> 6 <= this.regionHighY;
    }
    containsCoord(plane, x, y) {
        return plane >= this.minPlane && plane < this.minPlane + this.planes && x >> 6 >= this.regionStartX && x >> 6 <= this.regionEndX && y >> 6 >= this.regionStartY && y >> 6 <= this.regionEndY;
    }
    coord(x, y) {
        if (!this.containsPosition(x, y)) return undefined;
        return {
            plane: this.minPlane,
            x: this.regionStartX * 64 - this.regionLowX * 64 + x,
            y: this.regionStartY * 64 - this.regionLowY * 64 + y
        };
    }
    position(plane, x, y) {
        if (!this.containsCoord(plane, x, y)) return undefined;
        return {
            x: this.regionLowX * 64 - this.regionStartX * 64 + x,
            y: y + (this.regionLowY * 64 - this.regionStartY * 64)
        };
    }
    expandBounds(target) {
        target.regionLowX = Math.min(target.regionLowX, this.regionLowX);
        target.regionHighX = Math.max(target.regionHighX, this.regionHighX);
        target.regionLowY = Math.min(target.regionLowY, this.regionLowY);
        target.regionHighY = Math.max(target.regionHighY, this.regionHighY);
    }
}
class WorldMapSectionChunk {
    minPlane = 0;
    planes = 0;
    regionStartX = 0;
    regionStartChunkX = 0;
    regionStartY = 0;
    regionStartChunkY = 0;
    regionEndX = 0;
    regionEndChunkX = 0;
    regionEndY = 0;
    regionEndChunkY = 0;
    read(buffer) {
        this.minPlane = buffer.readUnsignedByte();
        this.planes = buffer.readUnsignedByte();
        this.regionStartX = buffer.readUnsignedShort();
        this.regionStartChunkX = buffer.readUnsignedByte();
        this.regionStartY = buffer.readUnsignedShort();
        this.regionStartChunkY = buffer.readUnsignedByte();
        this.regionEndX = buffer.readUnsignedShort();
        this.regionEndChunkX = buffer.readUnsignedByte();
        this.regionEndY = buffer.readUnsignedShort();
        this.regionEndChunkY = buffer.readUnsignedByte();
    }
    containsPosition(x, y) {
        return x >= (this.regionEndX << 6) + (this.regionEndChunkX << 3) && x <= (this.regionEndX << 6) + (this.regionEndChunkX << 3) + 7 && y >= (this.regionEndY << 6) + (this.regionEndChunkY << 3) && y <= (this.regionEndY << 6) + (this.regionEndChunkY << 3) + 7;
    }
    containsCoord(plane, x, y) {
        return plane >= this.minPlane && plane < this.minPlane + this.planes && x >= (this.regionStartX << 6) + (this.regionStartChunkX << 3) && x <= (this.regionStartX << 6) + (this.regionStartChunkX << 3) + 7 && y >= (this.regionStartY << 6) + (this.regionStartChunkY << 3) && y <= (this.regionStartY << 6) + (this.regionStartChunkY << 3) + 7;
    }
    coord(x, y) {
        if (!this.containsPosition(x, y)) return undefined;
        return {
            plane: this.minPlane,
            x: this.regionStartX * 64 - this.regionEndX * 64 + (this.regionStartChunkX * 8 - this.regionEndChunkX * 8) + x,
            y: this.regionStartY * 64 - this.regionEndY * 64 + y + (this.regionStartChunkY * 8 - this.regionEndChunkY * 8)
        };
    }
    position(plane, x, y) {
        if (!this.containsCoord(plane, x, y)) return undefined;
        return {
            x: this.regionEndX * 64 - this.regionStartX * 64 + x + (this.regionEndChunkX * 8 - this.regionStartChunkX * 8),
            y: y + (this.regionEndY * 64 - this.regionStartY * 64) + (this.regionEndChunkY * 8 - this.regionStartChunkY * 8)
        };
    }
    expandBounds(target) {
        target.regionLowX = Math.min(target.regionLowX, this.regionEndX);
        target.regionHighX = Math.max(target.regionHighX, this.regionEndX);
        target.regionLowY = Math.min(target.regionLowY, this.regionEndY);
        target.regionHighY = Math.max(target.regionHighY, this.regionEndY);
    }
}
function readWorldMapSection(buffer) {
    const type = buffer.readUnsignedByte();
    let section;
    switch(type){
        case 0:
            section = new WorldMapSection2();
            break;
        case 1:
            section = new WorldMapSection1();
            break;
        case 2:
            section = new WorldMapSection0();
            break;
        case 3:
            section = new WorldMapSectionChunk();
            break;
        default:
            throw new Error(`Unsupported world map section type ${type}`);
    }
    section.read(buffer);
    return section;
}
export const WORLD_MAP_GROUP = {
    details: 0,
    compositemap: 1,
    compositetexture: 2,
    area: 3,
    labels: 4
};
export function worldMapGroupId(index, name) {
    const byName = index.getArchiveId(name);
    if (byName >= 0) return byName;
    const id = WORLD_MAP_GROUP[name];
    return index.archiveExists(id) ? id : -1;
}
export function compositeMapFileFor(archive, area) {
    const data = archive?.get(area.id);
    return data && {
        data
    };
}
export class WorldMapArea {
    id = -1;
    internalName = "";
    externalName = "";
    origin = {
        plane: 0,
        x: 0,
        y: 0
    };
    unknownInt = -1;
    backgroundColor = -0x1000000;
    isMain = false;
    zoom = -1;
    sections = [];
    regionLowX = Number.MAX_SAFE_INTEGER;
    regionHighX = 0;
    regionLowY = Number.MAX_SAFE_INTEGER;
    regionHighY = 0;
    static decode(id, data) {
        const buffer = new ByteBuffer(data);
        const area = new WorldMapArea();
        area.id = id | 0;
        area.internalName = buffer.readString();
        area.externalName = buffer.readString();
        area.origin = readCoord(buffer);
        area.unknownInt = buffer.readInt();
        area.backgroundColor = buffer.readInt();
        buffer.readUnsignedByte();
        area.isMain = buffer.readUnsignedByte() === 1;
        area.zoom = buffer.readUnsignedByte();
        const sectionCount = buffer.readUnsignedByte();
        for(let i = 0; i < sectionCount; i++){
            area.sections.push(readWorldMapSection(buffer));
        }
        area.setBounds();
        return area;
    }
    setBounds() {
        for (const section of this.sections){
            section.expandBounds(this);
        }
        if (this.regionLowX === Number.MAX_SAFE_INTEGER) {
            this.regionLowX = 0;
            this.regionLowY = 0;
        }
    }
    containsPosition(x, y) {
        const regionX = Math.floor(x / 64);
        const regionY = Math.floor(y / 64);
        if (regionX < this.regionLowX || regionX > this.regionHighX || regionY < this.regionLowY || regionY > this.regionHighY) {
            return false;
        }
        return this.sections.some((section)=>section.containsPosition(x, y));
    }
    containsCoord(plane, x, y) {
        return this.sections.some((section)=>section.containsCoord(plane, x, y));
    }
    position(plane, x, y) {
        for (const section of this.sections){
            const pos = section.position(plane, x, y);
            if (pos) return pos;
        }
        return undefined;
    }
    coord(x, y) {
        for (const section of this.sections){
            const coord = section.coord(x, y);
            if (coord) return coord;
        }
        return undefined;
    }
    getOriginPacked() {
        return packWorldMapCoord(this.origin);
    }
    getWidthTiles() {
        return (this.regionHighX - this.regionLowX + 1) * 64;
    }
    getHeightTiles() {
        return (this.regionHighY - this.regionLowY + 1) * 64;
    }
    getBounds() {
        return {
            minX: this.regionLowX * 64,
            minY: this.regionLowY * 64,
            maxX: this.regionHighX * 64 + 63,
            maxY: this.regionHighY * 64 + 63
        };
    }
}
export class WorldMapState {
    areasById = new Map();
    areasByInternalName = new Map();
    mainArea;
    currentArea;
    zoomPercentage = 100;
    zoom = getWorldMapZoomScale(100);
    displayX = 0;
    displayY = 0;
    displayWidth = 512;
    displayHeight = 334;
    targetX = -1;
    targetY = -1;
    elementsEnabled = true;
    perpetualFlash = false;
    maxFlashCount = 3;
    cyclesPerFlash = 50;
    flashCount = -1;
    flashCycle = -1;
    currentEvent;
    disabledElements = new Set();
    disabledCategories = new Set();
    flashingElements = new Set();
    flashingCategories = new Set();
    loaded = false;
    displayPixelWidth = 0;
    displayPixelHeight = 0;
    tileIconsByAreaTile = new Map();
    staticIconsByAreaTile = new Map();
    elementMetadataResolver;
    iconIterator = [];
    iconIteratorIndex = 0;
    static empty() {
        return new WorldMapState();
    }
    static async load(index) {
        const state = new WorldMapState();
        if (!index) return state;
        const [archive, compositeMapArchive] = await Promise.all([
            index.getArchive(WORLD_MAP_GROUP.details),
            index.getArchive(WORLD_MAP_GROUP.compositemap)
        ]);
        for (const [id, data] of archive ?? []){
            const file = {
                id,
                data
            };
            try {
                const area = WorldMapArea.decode(file.id, file.data);
                state.areasById.set(area.id, area);
                state.areasByInternalName.set(area.internalName, area);
                if (area.isMain) {
                    state.mainArea = area;
                }
                const compositeMapFile = compositeMapArchive && compositeMapFileFor(compositeMapArchive, area);
                if (compositeMapFile) {
                    state.addStaticIcons(area.id, decodeCompositeMapIcons(compositeMapFile.data, true));
                }
            } catch (error) {
                console.log("[WorldMapState] Failed to decode world map area", {
                    fileId: file.id,
                    error
                });
            }
        }
        state.loaded = state.areasById.size > 0;
        state.currentArea = state.mainArea ?? state.areasById.values().next().value ?? undefined;
        if (state.currentArea) {
            if (state.currentArea.zoom > 0) state.setZoomPercentage(state.currentArea.zoom, true);
            state.jumpToSourceCoordOrOriginInstant(state.currentArea.origin.plane, state.currentArea.origin.x, state.currentArea.origin.y);
        }
        return state;
    }
    isLoaded() {
        return this.loaded;
    }
    getCurrentMapAreaId() {
        return this.currentArea?.id ?? -1;
    }
    getMapArea(id) {
        return this.areasById.get(id | 0);
    }
    getZoomScale() {
        return this.zoom;
    }
    getTargetZoomScale() {
        return getWorldMapZoomScale(this.zoomPercentage);
    }
    getDisplayPixelWidth() {
        return this.displayPixelWidth > 0 ? this.displayPixelWidth : this.displayWidth;
    }
    getDisplayPixelHeight() {
        return this.displayPixelHeight > 0 ? this.displayPixelHeight : this.displayHeight;
    }
    setDisplaySize(width, height) {
        this.displayPixelWidth = Math.max(0, width | 0);
        this.displayPixelHeight = Math.max(0, height | 0);
        this.recomputeDisplaySize();
    }
    setCurrentMapAreaId(id) {
        const area = this.getMapArea(id);
        if (!area) return;
        this.currentArea = area;
        if (area.zoom > 0) this.setZoomPercentage(area.zoom, true);
        this.jumpToSourceCoordOrOriginInstant(area.origin.plane, area.origin.x, area.origin.y);
    }
    setCurrentMapAreaAndPosition(plane, x, y) {
        const area = this.mapAreaAtCoord(plane, x, y) ?? this.mainArea ?? this.currentArea;
        if (!area) return;
        this.currentArea = area;
        if (area.zoom > 0) this.setZoomPercentage(area.zoom, true);
        this.jumpToSourceCoordOrOriginInstant(plane, x, y);
    }
    jumpToMapArea(mapAreaId, preferredCoord, fallbackCoord, forceFallback) {
        const area = this.getMapArea(mapAreaId);
        if (!area) return;
        this.currentArea = area;
        if (area.zoom > 0) this.setZoomPercentage(area.zoom, true);
        const coord = !forceFallback && area.containsCoord(preferredCoord.plane, preferredCoord.x, preferredCoord.y) ? preferredCoord : fallbackCoord;
        this.jumpToSourceCoordOrOriginInstant(coord.plane, coord.x, coord.y);
    }
    mapAreaAtCoord(plane, x, y) {
        for (const area of this.areasById.values()){
            if (area.containsCoord(plane, x, y)) return area;
        }
        return undefined;
    }
    setZoomPercentage(zoom, instant = false) {
        this.zoomPercentage = normalizeWorldMapZoomPercentage(zoom);
        if (instant) this.zoom = this.getTargetZoomScale();
        if (this.displayPixelWidth > 0 || this.displayPixelHeight > 0) {
            this.recomputeDisplaySize();
        }
    }
    recomputeDisplaySize() {
        const pixelsPerTile = this.getZoomScale();
        this.displayWidth = Math.max(0, Math.ceil(this.displayPixelWidth / pixelsPerTile));
        this.displayHeight = Math.max(0, Math.ceil(this.displayPixelHeight / pixelsPerTile));
    }
    setWorldMapPositionTarget(x, y) {
        if (!this.currentArea || !this.currentArea.containsPosition(x | 0, y | 0)) return;
        this.targetX = x | 0;
        this.targetY = y | 0;
    }
    setWorldMapPositionTargetInstant(x, y) {
        if (!this.currentArea) return;
        this.setDisplayPosition(x | 0, y | 0);
    }
    setDisplayPosition(x, y) {
        this.displayX = x | 0;
        this.displayY = y | 0;
        this.targetX = -1;
        this.targetY = -1;
    }
    jumpToSourceCoord(plane, x, y) {
        const position = this.currentArea?.position(plane | 0, x | 0, y | 0);
        if (position) {
            this.setWorldMapPositionTarget(position.x, position.y);
        }
    }
    jumpToSourceCoordInstant(plane, x, y) {
        const position = this.currentArea?.position(plane | 0, x | 0, y | 0);
        if (position) {
            this.setDisplayPosition(position.x, position.y);
        }
    }
    jumpToSourceCoordOrOriginInstant(plane, x, y) {
        const area = this.currentArea;
        if (!area) return;
        const position = area.position(plane | 0, x | 0, y | 0) ?? area.position(area.origin.plane, area.origin.x, area.origin.y);
        this.setDisplayPosition(position?.x ?? area.origin.x, position?.y ?? area.origin.y);
    }
    cycleZoom() {
        const target = this.getTargetZoomScale();
        const previous = this.zoom;
        if (this.zoom < target) this.zoom = Math.min(target, this.zoom + this.zoom / 30);
        else if (this.zoom > target) this.zoom = Math.max(target, this.zoom - this.zoom / 30);
        if (this.zoom === previous) return false;
        if (this.displayPixelWidth > 0 || this.displayPixelHeight > 0) this.recomputeDisplaySize();
        return true;
    }
    cycle() {
        const zoomChanged = this.cycleZoom();
        const flashChanged = this.cycleFlash() || zoomChanged;
        if (this.targetX === -1 || this.targetY === -1) {
            return flashChanged;
        }
        const deltaX = this.targetX - this.displayX;
        const deltaY = this.targetY - this.displayY;
        let stepX = deltaX;
        let stepY = deltaY;
        if (deltaX !== 0) {
            stepX = Math.trunc(deltaX / Math.min(8, Math.abs(deltaX)));
        }
        if (deltaY !== 0) {
            stepY = Math.trunc(deltaY / Math.min(8, Math.abs(deltaY)));
        }
        this.displayX = this.displayX + stepX | 0;
        this.displayY = this.displayY + stepY | 0;
        if (this.displayX === this.targetX && this.displayY === this.targetY) {
            this.targetX = -1;
            this.targetY = -1;
        }
        return flashChanged || stepX !== 0 || stepY !== 0;
    }
    sourceToDisplay(packedCoord) {
        const coord = unpackWorldMapCoord(packedCoord);
        return this.currentArea?.position(coord.plane, coord.x, coord.y);
    }
    displayToSource(packedCoord) {
        const coord = unpackWorldMapCoord(packedCoord);
        return this.currentArea?.coord(coord.x, coord.y);
    }
    coordInMap(mapAreaId, packedCoord) {
        const coord = unpackWorldMapCoord(packedCoord);
        return this.getMapArea(mapAreaId)?.containsCoord(coord.plane, coord.x, coord.y) ?? false;
    }
    getDisplayCoord() {
        const area = this.currentArea;
        if (!area) return undefined;
        const coord = area.coord(this.displayX | 0, this.displayY | 0);
        return coord ?? {
            plane: area.origin.plane,
            x: this.displayX | 0,
            y: this.displayY | 0
        };
    }
    setTileIcons(mapX, mapY, level, icons) {
        const areaId = this.currentArea?.id;
        if (areaId === undefined) return;
        const key = WorldMapState.getTileKey(mapX, mapY, level);
        const entries = [];
        for (const icon of icons){
            if ((icon.elementId | 0) < 0) continue;
            const sourcePlane = (icon.sourcePlane ?? level) | 0;
            const sourceX = (icon.sourceX ?? (mapX << 6) + (icon.localX | 0)) | 0;
            const sourceY = (icon.sourceY ?? (mapY << 6) + (icon.localY | 0)) | 0;
            const hasDisplayCoord = icon.displayX !== undefined && icon.displayY !== undefined;
            entries.push({
                element: icon.elementId | 0,
                category: icon.category | 0,
                spriteId: icon.spriteId | 0,
                coord: packWorldMapCoord({
                    plane: sourcePlane,
                    x: sourceX,
                    y: sourceY
                }),
                displayCoord: hasDisplayCoord ? packWorldMapCoord({
                    plane: (icon.displayPlane ?? sourcePlane) | 0,
                    x: icon.displayX | 0,
                    y: icon.displayY | 0
                }) : undefined
            });
        }
        let areaIcons = this.tileIconsByAreaTile.get(areaId);
        if (!areaIcons) {
            areaIcons = new Map();
            this.tileIconsByAreaTile.set(areaId, areaIcons);
        }
        if (entries.length > 0) areaIcons.set(key, entries);
        else areaIcons.delete(key);
    }
    removeTileIcons(mapX, mapY, level, areaId = this.currentArea?.id) {
        if (areaId === undefined) return;
        this.tileIconsByAreaTile.get(areaId)?.delete(WorldMapState.getTileKey(mapX, mapY, level));
    }
    clearTileIcons() {
        this.tileIconsByAreaTile.clear();
        this.iconIterator = [];
        this.iconIteratorIndex = 0;
    }
    setElementMetadataResolver(resolver) {
        this.elementMetadataResolver = resolver;
        this.iconIterator = [];
        this.iconIteratorIndex = 0;
    }
    resolveIconCategory(icon) {
        const category = (icon.category ?? -1) | 0;
        if (category >= 0) return category;
        return (this.elementMetadataResolver?.(icon.element | 0)?.category ?? -1) | 0;
    }
    getStaticIconsForTile(mapX, mapY, level) {
        const areaId = this.currentArea?.id;
        if (areaId === undefined) return [];
        return this.staticIconsByAreaTile.get(areaId)?.get(WorldMapState.getTileKey(mapX, mapY, level)) ?? [];
    }
    getIconsForTile(mapX, mapY, level) {
        const areaId = this.currentArea?.id;
        return areaId === undefined ? [] : this.getIconsForAreaTile(areaId, mapX, mapY, level);
    }
    getIconsForAreaTile(areaId, mapX, mapY, level) {
        const key = WorldMapState.getTileKey(mapX, mapY, level);
        const staticIcons = this.staticIconsByAreaTile.get(areaId)?.get(key);
        const tileIcons = this.tileIconsByAreaTile.get(areaId)?.get(key);
        if (!staticIcons || staticIcons.length === 0) return tileIcons ?? [];
        if (!tileIcons || tileIcons.length === 0) return staticIcons;
        return staticIcons.concat(tileIcons);
    }
    getIconDisplayCoord(icon) {
        if (icon.displayCoord !== undefined) return icon.displayCoord | 0;
        const area = this.currentArea;
        if (!area) return icon.coord | 0;
        const coord = unpackWorldMapCoord(icon.coord);
        const displayPosition = area.position(coord.plane, coord.x, coord.y);
        if (!displayPosition) return icon.coord | 0;
        return packWorldMapCoord({
            plane: coord.plane,
            x: displayPosition.x,
            y: displayPosition.y
        });
    }
    getNearestIconCoord(elementId, packedCoord) {
        const source = unpackWorldMapCoord(packedCoord);
        if (this.currentArea && !this.currentArea.containsPosition(source.x, source.y)) {
            return -1;
        }
        let nearest;
        let nearestDistance = Number.MAX_SAFE_INTEGER;
        for (const icon of this.getAreaIcons()){
            if ((icon.element | 0) !== (elementId | 0)) continue;
            const coord = unpackWorldMapCoord(this.getIconDisplayCoord(icon));
            const dx = coord.x - source.x;
            const dy = coord.y - source.y;
            const distance = dx * dx + dy * dy;
            if (distance < nearestDistance) {
                nearest = icon;
                nearestDistance = distance;
            }
        }
        return nearest ? this.getIconDisplayCoord(nearest) : -1;
    }
    iconStart() {
        this.iconIterator = this.getAreaIcons();
        this.iconIteratorIndex = 0;
        return this.iconNext();
    }
    iconNext() {
        while(this.iconIteratorIndex < this.iconIterator.length){
            const icon = this.iconIterator[this.iconIteratorIndex++];
            if ((icon.element | 0) !== -1) {
                return {
                    element: icon.element,
                    coord: this.getIconDisplayCoord(icon)
                };
            }
        }
        return undefined;
    }
    setElementEnabled(elementId, enabled) {
        if (enabled) this.disabledElements.delete(elementId | 0);
        else this.disabledElements.add(elementId | 0);
    }
    setCategoryEnabled(categoryId, enabled) {
        if (enabled) this.disabledCategories.delete(categoryId | 0);
        else this.disabledCategories.add(categoryId | 0);
    }
    isElementEnabled(elementId) {
        return !this.disabledElements.has(elementId | 0);
    }
    isCategoryEnabled(categoryId) {
        return !this.disabledCategories.has(categoryId | 0);
    }
    setMaxFlashCount(count) {
        if ((count | 0) >= 1) this.maxFlashCount = count | 0;
    }
    resetMaxFlashCount() {
        this.maxFlashCount = 3;
    }
    setCyclesPerFlash(cycles) {
        if ((cycles | 0) >= 1) this.cyclesPerFlash = cycles | 0;
    }
    resetCyclesPerFlash() {
        this.cyclesPerFlash = 50;
    }
    flashElement(elementId) {
        this.flashingElements.clear();
        this.flashingCategories.clear();
        this.flashingElements.add(elementId | 0);
        this.flashCount = 0;
        this.flashCycle = 0;
    }
    flashCategory(categoryId) {
        this.flashingElements.clear();
        this.flashingCategories.clear();
        this.flashingCategories.add(categoryId | 0);
        this.flashCount = 0;
        this.flashCycle = 0;
    }
    stopCurrentFlashes() {
        this.flashingElements.clear();
        this.flashingCategories.clear();
        this.flashCount = -1;
        this.flashCycle = -1;
    }
    hasActiveFlashes() {
        return this.flashingElements.size > 0 || this.flashingCategories.size > 0;
    }
    shouldFlashIcon(icon) {
        if (!this.hasActiveFlashes()) return false;
        if (this.flashCycle < 0 || this.cyclesPerFlash <= 0) return false;
        if (this.flashCycle % this.cyclesPerFlash >= this.cyclesPerFlash / 2) return false;
        if (this.flashingElements.has(icon.element | 0)) return true;
        const category = this.resolveIconCategory(icon);
        return category >= 0 && this.flashingCategories.has(category);
    }
    setCurrentEvent(event) {
        this.currentEvent = event;
    }
    getAreaIcons() {
        const icons = [];
        const area = this.currentArea;
        const iconGroups = [
            area ? this.staticIconsByAreaTile.get(area.id) : undefined,
            area ? this.tileIconsByAreaTile.get(area.id) : undefined
        ];
        for (const iconGroup of iconGroups){
            if (!iconGroup) continue;
            for (const tileIcons of iconGroup.values()){
                for (const icon of tileIcons){
                    if (area) {
                        const coord = unpackWorldMapCoord(icon.coord);
                        if (icon.displayCoord !== undefined) {
                            const displayCoord = unpackWorldMapCoord(icon.displayCoord);
                            if (!area.containsPosition(displayCoord.x, displayCoord.y)) continue;
                        } else if (!area.containsCoord(coord.plane, coord.x, coord.y)) continue;
                    }
                    icons.push(icon);
                }
            }
        }
        return icons;
    }
    addStaticIcons(areaId, icons) {
        let areaIcons = this.staticIconsByAreaTile.get(areaId | 0);
        if (!areaIcons) {
            areaIcons = new Map();
            this.staticIconsByAreaTile.set(areaId | 0, areaIcons);
        }
        for (const icon of icons){
            if ((icon.element | 0) < 0) continue;
            const coord = unpackWorldMapCoord(icon.coord);
            const mapX = coord.x >> 6;
            const mapY = coord.y >> 6;
            const key = WorldMapState.getTileKey(mapX, mapY, coord.plane);
            let tileIcons = areaIcons.get(key);
            if (!tileIcons) {
                tileIcons = [];
                areaIcons.set(key, tileIcons);
            }
            tileIcons.push(icon);
        }
    }
    isIconVisible(icon) {
        const category = this.resolveIconCategory(icon);
        return this.elementsEnabled && this.isElementEnabled(icon.element) && (category < 0 || this.isCategoryEnabled(category));
    }
    cycleFlash() {
        if (!this.hasActiveFlashes()) return false;
        this.flashCycle = (this.flashCycle < 0 ? 0 : this.flashCycle) + 1 | 0;
        if (this.cyclesPerFlash > 0 && this.flashCycle % this.cyclesPerFlash === 0) {
            this.flashCount = (this.flashCount < 0 ? 0 : this.flashCount) + 1 | 0;
            if (this.flashCount >= this.maxFlashCount && !this.perpetualFlash) {
                this.stopCurrentFlashes();
            }
        }
        return true;
    }
    static getTileKey(mapX, mapY, level) {
        return (((level | 0) & 0x3) << 16) + (((mapX | 0) & 0xff) << 8) + ((mapY | 0) & 0xff);
    }
}
