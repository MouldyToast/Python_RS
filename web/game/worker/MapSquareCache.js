import gameCache from "../../game-cache.json" with { type: "json" };
// Bump the format when the worker's geometry or lighting output changes.
const TERRAIN_FORMAT = 50; // All-plane builds share geometry and validate the selectors actually read.
// Bump when decoded ordinary squares or their worker inputs change.
const CACHE_FORMAT = 10;
export let MAX_SQUARES = 256;

export function setMapSquareCacheLimit(limit) {
    MAX_SQUARES = Math.max(1, Math.min(256, limit | 0));
}

// Geometry uses the resolved variants in source.variantKey. Minimap floor
// decorations can read additional selectors, including locs without models.
export function recordVarReads(vars, run) {
    const reads = new Map();
    function read(kind, id, value) {
        reads.set(`${kind},${id}`, [kind, id, value]);
        return value;
    }
    const result = run({
        getVarbit: id => read(0, id, vars.getVarbit(id)),
        getVarp: id => read(1, id, vars.getVarp(id)),
    });
    return {result, reads: [...reads.values()]};
}

export function varReadsMatch(vars, reads) {
    return reads.every(([kind, id, value]) => (kind === 0 ? vars.getVarbit(id) : vars.getVarp(id)) === value);
}

// Only base builds are persistent. Instance templates (including decks)
// and partial loc updates describe live scenes.
export function isCacheable(input) {
    return !input.instance && !input.locUpdate;
}

const encoder = new TextEncoder();

export async function terrainCacheKey({ scene, level, layers, heights, scrollingLayers, source, minimizeDrawCalls, allPlanes, roofCutawayGeometry, minimapVars }) {
    const textureLayers = [...layers].sort(([a], [b]) => a - b);
    const planeMode = allPlanes ? ["allPlanes"] : [];
    const roofMode = roofCutawayGeometry ? ["roofCutawayGeometry", 2] : [];
    const scrolling = [...scrollingLayers].sort((a, b) => a - b);
    if (source) {
        // Cache-backed source squares make their meshes and height borders reproducible.
        return `terrain:${JSON.stringify([TERRAIN_FORMAT, source.squares, allPlanes ? 0 : level,
            scene.smoothTerrain, source.variantKey, textureLayers, scrolling, !!minimizeDrawCalls, ...planeMode, ...roofMode])}`;
    }
    const input = JSON.stringify([TERRAIN_FORMAT, scene, level, minimapVars, textureLayers,
        [...heights].sort(([a], [b]) => a.localeCompare(b)), scrolling, !!minimizeDrawCalls, ...planeMode, ...roofMode]);
    const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", encoder.encode(input)));
    return "terrain:" + Array.from(hash, byte => byte.toString(16).padStart(2, "0")).join("");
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

export function createMapSquareCache(storage = globalThis.indexedDB) {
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
            if (result) tx.objectStore("sizes").put({ key, used: Date.now() });
            if (result?.chunks) restoreChunks?.(result.chunks);
            return result?.mesh;
        },
        async put(key, mesh, chunks) {
            const db = await open();
            if (!db) return;
            const tx = db.transaction(["meshes", "sizes"], "readwrite");
            const meshes = tx.objectStore("meshes"), sizes = tx.objectStore("sizes");
            meshes.put({mesh, chunks}, key);
            sizes.put({key, used: Date.now()});
            // The bridge stores both decoded sources and finished squares. Bound
            // each set by the current performance preset, without serialising
            // every mesh a second time on the path to the WebGL upload.
            const prefix = key.startsWith("square:") ? "square:" : "terrain:";
            const range = IDBKeyRange.bound(prefix, prefix + "\uffff");
            const excess = await requestResult(sizes.count(range)) - MAX_SQUARES;
            if (excess > 0) {
                const entries = await requestResult(sizes.getAll(range));
                entries.sort((a, b) => a.used - b.used);
                for (const entry of entries.slice(0, excess)) {
                    meshes.delete(entry.key);
                    sizes.delete(entry.key);
                }
            }
            // put() clones the data before the worker transfers its buffers.
            await new Promise((resolve, reject) => {
                tx.oncomplete = resolve;
                tx.onabort = () => reject(tx.error);
            });
        },
    };
}
