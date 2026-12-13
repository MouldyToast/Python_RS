import { ModelData } from "../model/ModelData.js";

export class Scene {
    static MAX_LEVELS = 4;
    static MAP_SQUARE_SIZE = 64;
    static MAP_SQUARE_BORDER_SIZE = 6;
    static UNITS_TILE_HEIGHT_BASIS = 8;
    static UNITS_LEVEL_HEIGHT = 240;

    constructor(levels, sizeX, sizeY) {
        this.locations = [];
        this.staticModels = new Map();
        this.sizeX = sizeX;
        this.sizeY = sizeY;
        const grid = (Type, border = 0) => Array.from({ length: levels }, () =>
            Array.from({ length: sizeX + border }, () => new Type(sizeY + border)));
        this.tileHeights = grid(Int32Array, 1);
        this.tileRenderFlags = grid(Uint8Array);
        this.tileOverlays = grid(Int16Array);
        this.tileUnderlays = grid(Uint16Array);
        this.tileShapes = grid(Uint8Array);
        this.tileRotations = grid(Uint8Array);
        this.tileLightOcclusions = grid(Uint8Array);
    }

    getCenterHeight(level, x, y) {
        const heights = this.tileHeights[level];
        return (heights[x][y] + heights[x][y + 1] + heights[x + 1][y] + heights[x + 1][y + 1]) >> 2;
    }

    light(lightX, lightY, lightZ) {
        const tiles = new Map();
        const key = (level, x, y) => (level * this.sizeX + x) * this.sizeY + y;
        const tileAt = (level, x, y) => {
            const index = key(level, x, y);
            if (!tiles.has(index)) tiles.set(index, {level, x, y, locs: []});
            return tiles.get(index);
        };
        for (const loc of this.locations) {
            if (loc.type >= 4 && loc.type <= 8) continue;
            if (!loc.models.some(part => part.modelKey !== undefined || part.seqId !== undefined)) continue;
            const tile = tileAt(loc.level, loc.x, loc.y);
            if (loc.type <= 3) tile.wall = loc;
            else if (loc.type === 22) tile.floor = loc;
            else {
                const large = loc.type === 10 || loc.type === 11;
                const width = large ? loc.sizeX : 1, length = large ? loc.sizeY : 1;
                if (loc.x + width > this.sizeX || loc.y + length > this.sizeY) continue;
                const occupied = [];
                for (let x = loc.x; x < loc.x + width; x++) {
                    for (let y = loc.y; y < loc.y + length; y++) occupied.push(tileAt(loc.level, x, y));
                }
                if (occupied.every(t => t.locs.length < 5)) {
                    for (const t of occupied) t.locs.push(loc);
                }
            }
        }
        // Lighting replaces each placement's ModelData immediately. Later tiles can
        // still see its occupied footprint but no longer merge against that model.
        for (const index of [...tiles.keys()].sort((a, b) => a - b)) {
            const tile = tiles.get(index);
            this.mergeTileGeometryNormals(tile, tiles, key);
            this.lightTileGeometry(tile, lightX, lightY, lightZ);
        }
    }

    mergeTileGeometryNormals(tile, tiles, key) {
        const mesh = part => this.staticModels.get(part?.modelKey);
        const mergeNeighbors = (loc, width, length, floor) => {
            for (const part of loc.models) {
                const model = mesh(part);
                if (!(model instanceof ModelData)) continue;
                const baseHeight = this.getCenterHeight(tile.level, tile.x, tile.y);
                for (let level = tile.level; level <= Math.min(this.tileHeights.length - 1, tile.level + Number(!floor)); level++) {
                    const same = level === tile.level;
                    for (let x = Math.max(0, tile.x - Number(!same)); x <= Math.min(this.sizeX - 1, tile.x + width); x++) {
                        for (let y = Math.max(0, tile.y - 1); y <= Math.min(this.sizeY - 1, tile.y + length); y++) {
                            if (same && x < tile.x + width && y < tile.y + length &&
                                (floor || y >= tile.y || x === tile.x)) continue;
                            const other = tiles.get(key(level, x, y));
                            if (!other) continue;
                            const dy = this.getCenterHeight(level, x, y) - baseHeight;
                            const neighbors = floor ? [other.floor] : [other.wall, ...other.locs];
                            for (const neighbor of neighbors) {
                                if (!neighbor) continue;
                                const large = neighbor.type === 10 || neighbor.type === 11;
                                const dx = (neighbor.x - tile.x) * 128 + ((large ? neighbor.sizeX : 1) - width) * 64;
                                const dz = (neighbor.y - tile.y) * 128 + ((large ? neighbor.sizeY : 1) - length) * 64;
                                for (const otherPart of neighbor.models) {
                                    const target = mesh(otherPart);
                                    if (target instanceof ModelData) ModelData.mergeNormals(model, target, dx, dy, dz, same);
                                }
                            }
                        }
                    }
                }
            }
        };
        if (tile.wall) {
            mergeNeighbors(tile.wall, 1, 1, false);
            const [first, second] = tile.wall.models.map(mesh);
            if (first instanceof ModelData && second instanceof ModelData) {
                ModelData.mergeNormals(first, second, 0, 0, 0, false);
            }
        }
        for (const loc of tile.locs) {
            if (loc.x !== tile.x || loc.y !== tile.y) continue;
            const large = loc.type === 10 || loc.type === 11;
            mergeNeighbors(loc, large ? loc.sizeX : 1, large ? loc.sizeY : 1, false);
        }
        if (tile.floor) mergeNeighbors(tile.floor, 1, 1, true);
    }

    lightTileGeometry(tile, lightX, lightY, lightZ) {
        for (const loc of [tile.wall, ...tile.locs, tile.floor]) {
            for (const part of loc?.models ?? []) {
                const model = this.staticModels.get(part.modelKey);
                if (model instanceof ModelData) {
                    this.staticModels.set(part.modelKey, model.light(model.ambient, model.contrast, lightX, lightY, lightZ));
                }
            }
        }
    }

    isWithinBounds(level, x, y) {
        return level >= 0 && level < Scene.MAX_LEVELS && x >= 0 && x < this.sizeX && y >= 0 && y < this.sizeY;
    }
}
