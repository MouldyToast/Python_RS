import gameCache from "../../game-cache.json" with { type: "json" };
// Bump the format when the worker's geometry or lighting output changes.
const TERRAIN_FORMAT = 53; // Complete texture levels, selector reads and packed geometry.
// Bump when decoded ordinary squares or their worker inputs change.
const CACHE_FORMAT = 11;
const sourcePrefix = `square:${gameCache.revision}:${gameCache.cache}:v${CACHE_FORMAT}:`;
const terrainPrefix = `terrain:${gameCache.revision}:${gameCache.cache}:v${TERRAIN_FORMAT}:`;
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
    return !input.instance && !input.worldEntity && !input.locUpdate && !input.locSourceUpdate &&
        !input.residentAnimations?.size && !input.extraNpcs?.length &&
        !Object.values(input.sceneLocUpdates ?? input.locUpdates ?? {}).some(changes => changes.length);
}

// Failed decodes throw in ArchiveTypeLoader. A missing animated model instead
// leaves its static fallback visible until the next complete build.
export function shouldStore(complete, data) {
    if (!complete || !data) return false;
    if (!data.animatedLocations?.length) return true;
    const installed = new Set(data.sceneryTracks?.filter(track => track.geometry).map(track => track.index));
    return data.animatedLocations.every(loc => installed.has(loc.index));
}

export function dropLoadedTextures(data, loadedTextureIds) {
    if (loadedTextureIds?.size) data.textures = data.textures.filter(([id]) => !loadedTextureIds.has(id));
}

const encoder = new TextEncoder();

export async function terrainCacheKey({ scene, level, layers, heights, scrollingLayers, source, textureSize, textures,
    minimizeDrawCalls, allPlanes, roofCutawayGeometry, minimapVars }) {
    const textureLayers = [...layers].sort(([a], [b]) => a - b);
    const planeMode = allPlanes ? ["allPlanes"] : [];
    const roofMode = roofCutawayGeometry ? ["roofCutawayGeometry", 2] : [];
    const scrolling = [...scrollingLayers].sort((a, b) => a - b);
    if (source) {
        // Cache-backed source squares make their meshes and height borders reproducible.
        return terrainPrefix + JSON.stringify([textureSize, source.squares, allPlanes ? 0 : level,
            scene.smoothTerrain, source.variantKey, textureLayers, scrolling, !!minimizeDrawCalls, ...planeMode, ...roofMode]);
    }
    const input = JSON.stringify([textureSize, textures, scene, level, minimapVars, textureLayers,
        [...heights].sort(([a], [b]) => a.localeCompare(b)), scrolling, !!minimizeDrawCalls, ...planeMode, ...roofMode]);
    const hash = new Uint8Array(await crypto.subtle.digest("SHA-256", encoder.encode(input)));
    return terrainPrefix + Array.from(hash, byte => byte.toString(16).padStart(2, "0")).join("");
}

// Ordinary squares contain all loc variants. The renderer applies live vars later.
export function cacheKey({ square, embedTextures }) {
    if (embedTextures || !Array.isArray(square) || square.length !== 2 ||
        !square.every(coord => Number.isInteger(coord) && coord >= 0 && coord <= 255)) return;
    return sourcePrefix + square.join(",");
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
                request.onblocked = () => {
                    globalThis.sceneProbe?.count("storage.blocked");
                    resolve(undefined);
                };
            });
        }
        return opening;
    }

    let purged = false;

    async function readSquare(key) {
        const layer = globalThis.sceneProbe && (key.startsWith(sourcePrefix) ? "source." : "mesh.");
        const end = globalThis.sceneProbe?.span(layer + "read");
        globalThis.sceneProbe?.count(layer + "read.attempt");
        try {
            const db = await open();
            if (!db) {
                globalThis.sceneProbe?.count(layer + "disabled");
                return;
            }
            const tx = db.transaction(["meshes", "sizes"], "readwrite");
            const entry = await requestResult(tx.objectStore("meshes").get(key));
            if (entry) tx.objectStore("sizes").put({key, used: Date.now()});
            globalThis.sceneProbe?.count(layer + (entry ? "hit" : "miss"));
            return entry;
        } catch {
            // A failed read is a cache miss.
            globalThis.sceneProbe?.count(layer + "readFailed");
        } finally {
            end?.();
        }
    }

    async function writeSquare(key, entry) {
        const layer = globalThis.sceneProbe && (key.startsWith(sourcePrefix) ? "source." : "mesh.");
        const end = globalThis.sceneProbe?.span(layer + "write");
        globalThis.sceneProbe?.count(layer + "write.attempt");
        try {
            const db = await open();
            if (!db) {
                globalThis.sceneProbe?.count(layer + "disabled");
                return;
            }
            const tx = db.transaction(["meshes", "sizes"], "readwrite");
            const meshes = tx.objectStore("meshes"), sizes = tx.objectStore("sizes");
            // IndexedDB clones the full entry before any filtering or transfer.
            meshes.put(entry, key);
            sizes.put({key, used: Date.now()});
            function drop(old) {
                globalThis.sceneProbe?.count(layer + (old.startsWith(sourcePrefix) || old.startsWith(terrainPrefix) ? "evictCapacityAttempt" : "purgeAttempt"));
                meshes.delete(old);
                sizes.delete(old);
            }
            if (!purged) {
                for (const old of await requestResult(sizes.getAllKeys())) {
                    if (!old.startsWith(sourcePrefix) && !old.startsWith(terrainPrefix)) drop(old);
                }
            }
            // Bound decoded sources separately from finished squares.
            const prefix = key.startsWith(sourcePrefix) ? sourcePrefix : terrainPrefix;
            const range = IDBKeyRange.bound(prefix, prefix + "\uffff");
            const excess = await requestResult(sizes.count(range)) - MAX_SQUARES;
            if (excess > 0) {
                const entries = await requestResult(sizes.getAll(range));
                const oldest = entries.filter(entry => entry.key !== key).sort((a, b) => a.used - b.used);
                for (const entry of oldest.slice(0, excess)) drop(entry.key);
            }
            await new Promise((resolve, reject) => {
                tx.oncomplete = resolve;
                tx.onabort = () => reject(tx.error);
            });
            purged = true;
            globalThis.sceneProbe?.count(layer + "committed");
        } catch {
            // A quota error or disabled storage must not prevent rendering.
            globalThis.sceneProbe?.count(layer + "writeFailed");
        } finally {
            end?.();
        }
    }

    return {readSquare, writeSquare};
}
