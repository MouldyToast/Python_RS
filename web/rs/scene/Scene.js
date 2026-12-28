import { CollisionMap } from "./CollisionMap.js";
import { ModelData } from "../model/ModelData.js";

export class Scene {
    static MAX_LEVELS = 4;
    static MAP_SQUARE_SIZE = 64;
    static MAP_SQUARE_BORDER_SIZE = 6;
    static UNITS_TILE_HEIGHT_BASIS = 8;
    static UNITS_LEVEL_HEIGHT = 240;

    constructor(levels, sizeX, sizeY, lightBorder = 0) {
        this.locations = [];
        this.staticModels = new Map();
        this.sizeX = sizeX;
        this.sizeY = sizeY;
        const grid = (Type, border = 0) => Array.from({ length: levels }, () =>
            Array.from({ length: sizeX + border }, () => new Type(sizeY + border)));
        this.collisionMaps = Array.from({length: levels}, () => new CollisionMap(sizeX, sizeY));
        this.tileHeights = grid(Int32Array, 1);
        this.tileRenderFlags = grid(Uint8Array);
        this.tileOverlays = grid(Int16Array);
        this.tileUnderlays = grid(Uint16Array);
        this.tileShapes = grid(Uint8Array);
        this.tileRotations = grid(Uint8Array);
        this.tileLightOcclusions = grid(Uint8Array, lightBorder);
    }

    // TSPS Scene.applyBridgeLinks collision pass. Render surfaces use the original planes.
    applyBridgeCollision() {
        const floorMask = 0x200000;

        // Wall flag masks for each direction (movement + projectile + route blockers)
        const WALL_WEST_ALL = 0x80 | 0x10000 | 0x20000000; // WALL_WEST variants
        const WALL_EAST_ALL = 0x8 | 0x1000 | 0x2000000; // WALL_EAST variants
        const WALL_SOUTH_ALL = 0x20 | 0x4000 | 0x8000000; // WALL_SOUTH variants
        const WALL_NORTH_ALL = 0x2 | 0x400 | 0x800000; // WALL_NORTH variants

        // First pass: demote bridge tile collision
        for (let x = 0; x < this.sizeX; x++) {
            for (let y = 0; y < this.sizeY; y++) {
                if ((this.tileRenderFlags[1][x][y] & 0x2) === 2) {
                    // When tiles are demoted, collision must also be shifted down.
                    // Save collision from upper planes before shifting
                    const collision1 = this.collisionMaps[1]?.getFlag(x, y) ?? 0;
                    const collision2 = this.collisionMaps[2]?.getFlag(x, y) ?? 0;
                    const collision3 = this.collisionMaps[3]?.getFlag(x, y) ?? 0;

                    // Shift collision down one plane (matching tile demotion)
                    // Preserve floor collision (0x200000) at each destination level as it was
                    // already set correctly by setFloorCollision() before bridge demotion

                    // Plane 0 gets non-floor collision from plane 1, keeping its floor collision
                    if (this.collisionMaps[0]) {
                        const floor0 = this.collisionMaps[0].getFlag(x, y) & floorMask;
                        this.collisionMaps[0].setFlag(x, y, (collision1 & ~floorMask) | floor0);
                    }
                    // Plane 1 gets non-floor collision from plane 2, keeping its floor collision
                    if (this.collisionMaps[1]) {
                        const floor1 = collision1 & floorMask;
                        this.collisionMaps[1].setFlag(x, y, (collision2 & ~floorMask) | floor1);
                    }
                    // Plane 2 gets non-floor collision from plane 3, keeping its floor collision
                    if (this.collisionMaps[2]) {
                        const floor2 = collision2 & floorMask;
                        this.collisionMaps[2].setFlag(x, y, (collision3 & ~floorMask) | floor2);
                    }
                    // Plane 3 is cleared (was shifted to plane 2)
                    if (this.collisionMaps[3]) {
                        const floor3 = collision3 & floorMask;
                        this.collisionMaps[3].setFlag(x, y, floor3);
                    }
                }
            }
        }

        // Second pass: copy wall flags from adjacent non-bridge tiles to plane 0
        // This fixes pathfinding from bridge (plane 0) to non-bridge (plane 1) tiles
        for (let x = 0; x < this.sizeX; x++) {
            for (let y = 0; y < this.sizeY; y++) {
                if ((this.tileRenderFlags[1][x][y] & 0x2) !== 2) {
                    continue; // Not a bridge tile
                }

                const cm0 = this.collisionMaps[0];
                const cm1 = this.collisionMaps[1];
                if (!cm0 || !cm1) continue;

                // Check west neighbor (x-1, y) - if not a bridge, copy its WALL_EAST to plane 0
                if (x > 0 && (this.tileRenderFlags[1][x - 1][y] & 0x2) !== 2) {
                    const neighborFlags = cm1.getFlag(x - 1, y);
                    const wallFlags = neighborFlags & WALL_EAST_ALL;
                    if (wallFlags) {
                        cm0.flag(x - 1, y, wallFlags);
                    }
                }

                // Check east neighbor (x+1, y) - if not a bridge, copy its WALL_WEST to plane 0
                if (x < this.sizeX - 1 && (this.tileRenderFlags[1][x + 1][y] & 0x2) !== 2) {
                    const neighborFlags = cm1.getFlag(x + 1, y);
                    const wallFlags = neighborFlags & WALL_WEST_ALL;
                    if (wallFlags) {
                        cm0.flag(x + 1, y, wallFlags);
                    }
                }

                // Check south neighbor (x, y-1) - if not a bridge, copy its WALL_NORTH to plane 0
                if (y > 0 && (this.tileRenderFlags[1][x][y - 1] & 0x2) !== 2) {
                    const neighborFlags = cm1.getFlag(x, y - 1);
                    const wallFlags = neighborFlags & WALL_NORTH_ALL;
                    if (wallFlags) {
                        cm0.flag(x, y - 1, wallFlags);
                    }
                }

                // Check north neighbor (x, y+1) - if not a bridge, copy its WALL_SOUTH to plane 0
                if (y < this.sizeY - 1 && (this.tileRenderFlags[1][x][y + 1] & 0x2) !== 2) {
                    const neighborFlags = cm1.getFlag(x, y + 1);
                    const wallFlags = neighborFlags & WALL_SOUTH_ALL;
                    if (wallFlags) {
                        cm0.flag(x, y + 1, wallFlags);
                    }
                }
            }
        }
    }

    getCenterHeight(level, x, y) {
        const heights = this.tileHeights[level];
        return (heights[x][y] + heights[x][y + 1] + heights[x + 1][y] + heights[x + 1][y + 1]) >> 2;
    }

    light(lightX, lightY, lightZ) {
        const end = globalThis.sceneProbe?.span("normals");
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
        end?.();
    }

    mergeTileGeometryNormals(tile, tiles, key) {
        const mesh = part => this.staticModels.get(part?.modelKey);
        if (tile.wall) {
            const [first, second] = tile.wall.models.map(mesh);
            if (first instanceof ModelData) this.mergeLargeLocNormals(first, tile, tiles, key, 1, 1);
            if (second instanceof ModelData) this.mergeLargeLocNormals(second, tile, tiles, key, 1, 1);
            if (first instanceof ModelData && second instanceof ModelData)
                ModelData.mergeNormals(first, second, 0, 0, 0, false);
        }
        for (const loc of tile.locs) {
            if (loc.x !== tile.x || loc.y !== tile.y) continue;
            const model = mesh(loc.models[0]);
            if (!(model instanceof ModelData)) continue;
            const large = loc.type === 10 || loc.type === 11;
            this.mergeLargeLocNormals(model, tile, tiles, key, large ? loc.sizeX : 1, large ? loc.sizeY : 1);
        }
        const floor = mesh(tile.floor?.models[0]);
        if (floor instanceof ModelData) this.mergeFloorNormals(floor, tile, tiles, key);
    }

    mergeLargeLocNormals(model, tile, tiles, key, width, length) {
        const baseHeight = this.getCenterHeight(tile.level, tile.x, tile.y);
        const endX = tile.x + width, endY = tile.y + length;
        for (let level = tile.level; level <= tile.level + 1 && level < this.tileHeights.length; level++) {
            const same = level === tile.level;
            for (let x = Math.max(0, tile.x - Number(!same)); x <= endX && x < this.sizeX; x++) {
                for (let y = Math.max(0, tile.y - 1); y <= endY && y < this.sizeY; y++) {
                    if (same && x < endX && y < endY && (y >= tile.y || x === tile.x)) continue;
                    const other = tiles.get(key(level, x, y));
                    if (!other) continue;
                    const dy = this.getCenterHeight(level, x, y) - baseHeight;
                    for (const neighbor of [other.wall, ...other.locs]) {
                        if (!neighbor) continue;
                        const large = neighbor.type === 10 || neighbor.type === 11;
                        const dx = (neighbor.x - tile.x) * 128 + ((large ? neighbor.sizeX : 1) - width) * 64;
                        const dz = (neighbor.y - tile.y) * 128 + ((large ? neighbor.sizeY : 1) - length) * 64;
                        for (const part of neighbor.models) {
                            const target = this.staticModels.get(part.modelKey);
                            if (target instanceof ModelData) ModelData.mergeNormals(model, target, dx, dy, dz, same);
                        }
                    }
                }
            }
        }
    }

    mergeFloorNormals(model, tile, tiles, key) {
        const baseHeight = this.getCenterHeight(tile.level, tile.x, tile.y);
        for (let x = tile.x; x <= tile.x + 1 && x < this.sizeX; x++) {
            for (let y = Math.max(0, tile.y - 1); y <= tile.y + 1 && y < this.sizeY; y++) {
                if (x === tile.x && y <= tile.y) continue;
                const floor = tiles.get(key(tile.level, x, y))?.floor;
                const target = this.staticModels.get(floor?.models[0].modelKey);
                if (!(target instanceof ModelData)) continue;
                ModelData.mergeNormals(model, target, (x - tile.x) * 128,
                    this.getCenterHeight(tile.level, x, y) - baseHeight, (y - tile.y) * 128, true);
            }
        }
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
