export class Scene {
    static MAX_LEVELS = 4;
    static MAP_SQUARE_SIZE = 64;
    static UNITS_TILE_HEIGHT_BASIS = 8;
    static UNITS_LEVEL_HEIGHT = 240;

    constructor(levels, sizeX, sizeY) {
        this.locations = [];
        this.sizeX = sizeX;
        this.sizeY = sizeY;
        const grid = Type => Array.from({ length: levels }, () =>
            Array.from({ length: sizeX }, () => new Type(sizeY)));
        this.tileHeights = grid(Int32Array);
        this.tileRenderFlags = grid(Uint8Array);
        this.tileOverlays = grid(Int16Array);
        this.tileUnderlays = grid(Uint16Array);
        this.tileShapes = grid(Uint8Array);
        this.tileRotations = grid(Uint8Array);
        this.tileLightOcclusions = grid(Uint8Array);
    }

    isWithinBounds(level, x, y) {
        return level >= 0 && level < Scene.MAX_LEVELS && x >= 0 && x < this.sizeX && y >= 0 && y < this.sizeY;
    }
}
