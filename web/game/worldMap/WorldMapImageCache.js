import { isHandheldDevice } from "../../common/utils/DeviceUtil.js";

const MAX_BYTES = isHandheldDevice ? 12582912 : 37748736;
const BASE_PENDING = isHandheldDevice ? 4 : 8;
const MAX_PENDING = isHandheldDevice ? 48 : 128;
const MAX_FAILED = isHandheldDevice ? 64 : 256;
const RETRY_MS = 2500;
const PREFETCH_STALE_MS = 5000;

function pixelsPerTile(scale) {
    return Math.max(1, Math.min(8, Math.ceil(scale)));
}

function getWorldMapImageKey(areaId, mapX, mapY, level, size) {
    return `${areaId}:${mapX}:${mapY}:${level}:${size}`;
}

export function getWorldMapRetainedSquares(bounds, displayX, displayY, width, height, scale, level, margin = 0) {
    const spanX = width / (2 * scale) + margin;
    const spanY = height / (2 * scale) + margin;
    const minMapX = Math.max(bounds.minX >> 6, Math.floor((displayX - spanX) / 64));
    const maxMapX = Math.min(bounds.maxX >> 6, Math.floor((displayX + spanX) / 64));
    const minMapY = Math.max(bounds.minY >> 6, Math.floor((displayY - spanY) / 64));
    const maxMapY = Math.min(bounds.maxY >> 6, Math.floor((displayY + spanY) / 64));
    const squares = [];
    for (let mapY = minMapY; mapY <= maxMapY; mapY++) {
        for (let mapX = minMapX; mapX <= maxMapX; mapX++) {
            const dx = mapX * 64 + 32 - displayX;
            const dy = mapY * 64 + 32 - displayY;
            squares.push({mapX, mapY, level, distance: dx * dx + dy * dy});
        }
    }
    return squares.sort((a, b) => a.distance - b.distance);
}

export class WorldMapImageCache {
    constructor(worker, worldMap) {
        this.worker = worker;
        this.worldMap = worldMap;
        this.worldMapImageTiles = new Map();
        this.pending = new Set();
        this.failed = new Map();
        this.retained = new Set();
        this.epoch = 0;
        this.bytes = 0;
    }

    cancelLoads() {
        this.epoch++;
        this.worker.cancelWorldMapTiles();
        this.pending.clear();
        this.failed.clear();
        this.retained.clear();
    }

    clearWorldMapImages() {
        this.cancelLoads();
        for (const key of this.worldMapImageTiles.keys()) this.evict(key);
        this.worldMap.worldMapState.clearTileIcons();
        this.worldMap.worldMapIconCache.clear();
    }

    findBestCachedImageId(areaId, {mapX, mapY, level}, scale) {
        const needed = pixelsPerTile(scale);
        for (let size = needed; size <= 8; size++) {
            const key = getWorldMapImageKey(areaId, mapX, mapY, level, size);
            if (this.worldMapImageTiles.has(key)) return key;
        }
        for (let size = needed - 1; size > 0; size--) {
            const key = getWorldMapImageKey(areaId, mapX, mapY, level, size);
            if (this.worldMapImageTiles.has(key)) return key;
        }
    }

    retainWorldMapImageTiles(area, squares, zoom, targetZoom) {
        const size = pixelsPerTile(targetZoom);
        const viewportKey = `${area.id}:${targetZoom}`;
        if (viewportKey !== this.viewportKey) {
            this.cancelLoads();
            this.viewportKey = viewportKey;
        }
        const retained = new Set();
        for (const square of squares) {
            const {mapX, mapY, level} = square;
            retained.add(getWorldMapImageKey(area.id, mapX, mapY, level, size));
            const standIn = this.findBestCachedImageId(area.id, square, zoom);
            if (standIn !== undefined) retained.add(standIn);
        }
        this.retained = retained;
        this.prune();
        const pendingLimit = Math.max(BASE_PENDING, Math.min(MAX_PENDING, squares.length));
        for (const square of squares) {
            if (this.pending.size >= pendingLimit) break;
            this.queueLoadWorldMapImage(area, square, size);
        }
        return pendingLimit;
    }

    getWorldMapImageSource(area, square, zoom, priority) {
        const key = this.findBestCachedImageId(area.id, square, zoom);
        const tile = this.worldMapImageTiles.get(key);
        if (tile) {
            tile.drawnAt = performance.now();
            tile.access = tile.drawnAt + priority;
        }
        return tile;
    }

    prefetchWorldMapImageTiles(area, squares, zoom, pendingLimit) {
        const size = pixelsPerTile(zoom), tileBytes = (64 * size) ** 2 * 4;
        const limit = Math.min(8, pendingLimit >> 1);
        let room = MAX_BYTES - this.bytes - this.pending.size * tileBytes;
        for (const square of squares) {
            if (this.pending.size >= limit) return;
            const key = getWorldMapImageKey(area.id, square.mapX, square.mapY, square.level, size);
            if (!this.canLoad(key)) continue;
            if (room < tileBytes) {
                const before = performance.now() - PREFETCH_STALE_MS;
                const stale = [...this.worldMapImageTiles.entries()].filter(([id, tile]) =>
                    tile.size === size && !this.retained.has(id) && tile.drawnAt < before);
                if (room + stale.reduce((sum, [, tile]) => sum + tile.bytes, 0) < tileBytes) return;
                stale.sort((a, b) => a[1].drawnAt - b[1].drawnAt);
                for (const [id, tile] of stale) {
                    room += tile.bytes;
                    this.evict(id);
                    if (room >= tileBytes) break;
                }
            }
            if (this.queueLoadWorldMapImage(area, square, size)) room -= tileBytes;
        }
    }

    canLoad(key) {
        return !this.worldMapImageTiles.has(key) && !this.pending.has(key) &&
            (this.failed.get(key) ?? -Infinity) + RETRY_MS <= performance.now();
    }

    queueLoadWorldMapImage(area, {mapX, mapY, level}, size) {
        const key = getWorldMapImageKey(area.id, mapX, mapY, level, size);
        if (!this.canLoad(key)) return false;
        const epoch = this.epoch;
        this.pending.add(key);
        this.failed.delete(key);
        void this.worker.loadWorldMapTile({area: {id: area.id, backgroundColor: area.backgroundColor}, mapX, mapY,
            pixelsPerTile: size}).then(tile => {
            const state = this.worldMap.worldMapState;
            if (epoch !== this.epoch || state.currentArea?.id !== area.id) return;
            if (tile) {
                const now = performance.now();
                const {icons, ...raster} = tile;
                const bytes = raster.pixels.byteLength;
                this.worldMapImageTiles.set(key, {...raster, size, bytes, access: now, drawnAt: -Infinity});
                this.bytes += bytes;
                state.setTileIcons(mapX, mapY, level, icons ?? []);
                this.worldMap.worldMapIconCache.delete(`${area.id}:${mapX}:${mapY}:${level}`);
                this.prune();
            } else this.rememberFailed(key);
        }).catch(error => {
            if (epoch !== this.epoch) return;
            this.rememberFailed(key);
            console.warn("Could not load world map square", area.id, mapX, mapY, error);
        }).finally(() => {
            if (epoch !== this.epoch) return;
            this.pending.delete(key);
            this.worldMap.requestRender();
        });
        return true;
    }

    rememberFailed(key) {
        if (this.failed.size >= MAX_FAILED) this.failed.delete(this.failed.keys().next().value);
        this.failed.set(key, performance.now());
    }

    prune() {
        if (this.bytes <= MAX_BYTES) return;
        const candidates = [...this.worldMapImageTiles.entries()].filter(([key]) => !this.retained.has(key));
        candidates.sort((a, b) => a[1].access - b[1].access);
        for (const [key] of candidates) {
            this.evict(key);
            if (this.bytes <= MAX_BYTES) break;
        }
    }

    evict(key) {
        const tile = this.worldMapImageTiles.get(key);
        if (tile.texture) tile.gl.deleteTexture(tile.texture);
        this.bytes -= tile.bytes;
        this.worldMapImageTiles.delete(key);
        const squareKey = key.slice(0, key.lastIndexOf(":"));
        for (let size = 1; size <= 8; size++) {
            if (this.worldMapImageTiles.has(`${squareKey}:${size}`)) return;
        }
        const [areaId, mapX, mapY, level] = squareKey.split(":").map(Number);
        this.worldMap.worldMapState.removeTileIcons(mapX, mapY, level, areaId);
        this.worldMap.worldMapIconCache.delete(squareKey);
    }
}
