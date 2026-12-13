import gameCache from "../../game-cache.json" with { type: "json" };
// Bump the format when the worker's geometry or lighting output changes.
const TERRAIN_FORMAT = 49; // Include authored pick faces for ordinary squares.
// Bump when decoded ordinary squares or their worker inputs change.
const CACHE_FORMAT = 10;
export let MAX_SQUARES = 256;

export function setMapSquareCacheLimit(limit) {
    MAX_SQUARES = Math.max(1, Math.min(256, limit | 0));
}

const MAX_BYTES = 256 * 1024 * 1024;
const encoder = new TextEncoder();

export async function terrainCacheKey({ scene, level, layers, heights, scrollingLayers, source, minimizeDrawCalls, allPlanes, roofCutawayGeometry, instance, worldEntity, minimapVars }) {
    const textureLayers = [...layers].sort(([a], [b]) => a - b);
    const planeMode = worldEntity ? ["worldEntity"] : instance ? ["instance"] : allPlanes ? ["allPlanes"] : [];
    const roofMode = roofCutawayGeometry ? ["roofCutawayGeometry", 2] : [];
    const scrolling = [...scrollingLayers].sort((a, b) => a - b);
    if (source) {
        // Cache-backed source squares make their meshes and height borders reproducible.
        return `terrain:${JSON.stringify([TERRAIN_FORMAT, source.squares, level,
            scene.smoothTerrain, source.variantKey, minimapVars, textureLayers, scrolling, !!minimizeDrawCalls, ...planeMode, ...roofMode])}`;
    }
    const input = JSON.stringify([TERRAIN_FORMAT, scene, level, minimapVars, textureLayers,
        [...heights].sort(([a], [b]) => a.localeCompare(b)), scrolling, !!minimizeDrawCalls, ...planeMode, ...roofMode]);
    const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", encoder.encode(input)));
    return Array.from(hash, byte => byte.toString(16).padStart(2, "0")).join("");
}

// Ordinary squares contain all loc variants. The renderer applies live vars later.
export function cacheKey({ square, embedTextures }) {
    if (embedTextures || !Array.isArray(square) || square.length !== 2 ||
        !square.every(coord => Number.isInteger(coord) && coord >= 0 && coord <= 255)) return;
    return `square:${gameCache.revision}:${gameCache.cache}:v${CACHE_FORMAT}:${square.join(",")}`;
}

function requestResult(request) {
    return new Promise((resolve, reject) => {
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
    });
}

export function createMapSquareCache(storage = globalThis.indexedDB, maxBytes = MAX_BYTES) {
    let opening;
    function open() {
        if (!storage) return Promise.resolve();
        if (!opening) {
            // A blocked or unavailable cache must not prevent terrain loading.
            opening = new Promise((resolve, reject) => {
                const request = storage.open("python-rs-terrain", 1);
                request.onupgradeneeded = () => {
                    request.result.createObjectStore("meshes");
                    request.result.createObjectStore("sizes", { keyPath: "key" });
                };
                request.onsuccess = () => {
                    request.result.onversionchange = () => {
                        request.result.close();
                        opening = undefined;
                    };
                    resolve(request.result);
                };
                request.onerror = () => reject(request.error);
                request.onblocked = () => resolve(undefined);
            });
        }
        return opening;
    }

    return {
        async get(key, restoreChunks) {
            const db = await open();
            if (!db) return;
            const tx = db.transaction(["meshes", "sizes"], "readwrite");
            const result = await requestResult(tx.objectStore("meshes").get(key));
            if (result) tx.objectStore("sizes").put({ key, ...result.usage, used: Date.now() });
            if (result?.chunks) restoreChunks?.(result.chunks);
            return result?.mesh;
        },
        async put(key, mesh, chunks) {
            const db = await open();
            if (!db) return;
            const { geometry, terrainVertices, floor, indices, heightMapTextureData, doors, nativeScenery, roofLocPlanes, roofTerrainPlanes,
                tileRenderFlags, bridgeSurfaceFlags, tilePresenceByLevel, tileLocOffsetsByLevel,
                tileLocIdsByLevel, tileLocTypeRotByLevel, terrainPickTileOffsets, terrainPickVertices, terrainPickPlanes, sceneryTracks, minimapBlobs, terrainBorder, terrainBorderBridges, ...metadata } = mesh;
            const tileBytes = [tileRenderFlags, bridgeSurfaceFlags, tilePresenceByLevel, tileLocOffsetsByLevel,
                tileLocIdsByLevel, tileLocTypeRotByLevel, terrainPickTileOffsets, terrainPickVertices, terrainPickPlanes].flat().reduce((total, array) => total + (array?.byteLength ?? 0), 0);
            const trackGeometry = new Set();
            const tracks = sceneryTracks?.map(({geometry, ...track}) => {
                if (geometry) trackGeometry.add(geometry);
                return track;
            });
            const trackBytes = [...trackGeometry].reduce((size, {vertices, indices, ranges}) =>
                size + vertices.byteLength + indices.byteLength + encoder.encode(JSON.stringify(ranges)).byteLength, 0);
            const minimapBytes = minimapBlobs?.reduce((total, blob) => total + blob.size, 0) ?? 0;
            // Chunk vertices share the mesh buffer. Count the additional metadata only.
            let chunkBytes = 0;
            for (const {signature, fragment} of chunks?.values() ?? []) {
                for (const ranges of [fragment.sceneryRanges, fragment.translucentLocations]) {
                    for (const range of ranges) chunkBytes += range.restY?.byteLength ?? 0;
                }
                chunkBytes += signature.length * 2 + encoder.encode(JSON.stringify(fragment,
                    (_, value) => ArrayBuffer.isView(value) ? undefined : value)).byteLength;
            }
            const sceneryBytes = [nativeScenery, doors?.nativeScenery].reduce((total, data) => total +
                (data ? data.vertices.byteLength + data.indices.byteLength + data.modelTextureData.byteLength : 0), 0);
            const doorBytes = doors ? doors.geometry.byteLength + (doors.roofLocPlanes?.byteLength ?? 0) : 0;
            const roofBytes = (roofLocPlanes?.byteLength ?? 0) + (roofTerrainPlanes?.byteLength ?? 0);
            const bytes = sceneryBytes + roofBytes + chunkBytes + tileBytes + trackBytes + minimapBytes + doorBytes + (geometry?.byteLength ?? 0) + (terrainVertices?.byteLength ?? 0) +
                (floor?.byteLength ?? 0) + (indices?.byteLength ?? 0) +
                (heightMapTextureData?.byteLength ?? 0) + (terrainBorder?.byteLength ?? 0) + (terrainBorderBridges?.byteLength ?? 0) + encoder.encode(JSON.stringify({...metadata, sceneryTracks: tracks})).byteLength;
            if (bytes > maxBytes) return;
            const tx = db.transaction(["meshes", "sizes"], "readwrite");
            const meshes = tx.objectStore("meshes"), sizes = tx.objectStore("sizes");
            const entries = (await requestResult(sizes.getAll()))
                .filter(entry => entry.key !== key).sort((a, b) => a.used - b.used);
            let total = bytes + entries.reduce((sum, entry) => sum + entry.bytes, 0);
            let excessSquares = key.startsWith("square:")
                ? entries.filter(entry => entry.key.startsWith("square:")).length + 1 - MAX_SQUARES
                : 0;
            for (const entry of entries) {
                if (total <= maxBytes && excessSquares <= 0) break;
                const isSquare = entry.key.startsWith("square:");
                if (total <= maxBytes && !isSquare) continue;
                meshes.delete(entry.key);
                sizes.delete(entry.key);
                total -= entry.bytes;
                if (isSquare) excessSquares--;
            }
            meshes.put({ mesh, chunks, usage: { bytes } }, key);
            sizes.put({ key, bytes, used: Date.now() });
            // put() clones the data before the worker transfers its buffers.
            await new Promise((resolve, reject) => {
                tx.oncomplete = resolve;
                tx.onabort = () => reject(tx.error);
            });
        },
    };
}
