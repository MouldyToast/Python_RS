import gameCache from "../../game-cache.json" with { type: "json" };
// Bump the format when the worker's geometry or lighting output changes.
const TERRAIN_FORMAT = 67; // Linked bridge walls and signed minimap sprite slots.
// Bump when decoded ordinary squares or their worker inputs change.
const CACHE_FORMAT = 14;
const sourcePrefix = `square:${gameCache.revision}:${gameCache.cache}:v${CACHE_FORMAT}:`;
const terrainPrefix = `terrain:${gameCache.revision}:${gameCache.cache}:v${TERRAIN_FORMAT}:`;
// Separate namespace. Legacy terrain records require an already decoded source.
const completedPrefix = `completed:${gameCache.revision}:${gameCache.cache}:v1:`;
const prefixes = [sourcePrefix, terrainPrefix, completedPrefix];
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
    return !input.instance && !input.worldEntity && !input.overrideRenderPos && !input.minimapOnly &&
        !input.farOnly && !input.pendingChange && !input.reuseMinimapTerrain && !input.locUpdate && !input.locSourceUpdate &&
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

export function touchesSquare([mx, my], {x, y, level, moveToX, moveToY}) {
    const inside = (x, y) => !Number.isInteger(x) || !Number.isInteger(y) ||
        (x >= mx * 64 - 6 && x < mx * 64 + 70 && y >= my * 64 - 6 && y < my * 64 + 70);
    return !Number.isInteger(level) || level < 0 || level > 3 || inside(x, y) ||
        ((moveToX !== undefined || moveToY !== undefined) && inside(moveToX, moveToY));
}

// Diagnostic reason and production admission use the same decision.
export function completedExclusion(input) {
    if (!input.persistentCache) return "disabled";
    if (!cacheKey(input) || !input.allPlanes) return "source";
    if (input.worldEntity || input.instance || input.overrideRenderPos || input.farOnly) return "special";
    if (input.minimapOnly || input.locOnly || input.doorOnly || input.locUpdate || input.locSourceUpdate) return "partial";
    if (input.extraNpcs?.length || input.extraLocs?.length || input.residentAnimations?.size) return "extras";
    if (input.pendingChange) return "pending";
    for (const changes of [input.locUpdates, input.sceneLocUpdates]) {
        for (const [kind, list] of Object.entries(changes ?? {})) {
            if (list.length) return kind === "locAnimationOverrides" ? "animation" :
                kind === "locOverrides" ? "removal" : kind === "extraLocs" ? "addition" : "edit";
        }
    }
    for (const edits of [input.locOverrides, input.locSpawns, input.terrainOverrides]) {
        for (const [key, change] of edits ?? []) {
            const [x, y, level] = String(key).split(",").map(v => v.trim() ? Number(v) : NaN);
            if (touchesSquare(input.square, {...change, x, y, level})) return "override";
        }
    }
    for (const id of input.mapRegionReplacements?.keys() ?? []) {
        if (!Number.isInteger(id) || id < 0 || id > 65535 ||
            Math.abs((id >> 8) - input.square[0]) <= 1 && Math.abs((id & 255) - input.square[1]) <= 1) return "region";
    }
}

// This key permits a fragment lookup only. Dynamic inputs must still run
// the loader, including all transforms, neighbour lighting and clipping.
export function fragmentCacheKey(input) {
    if (input.locUpdate === "door" || (input.pendingChange && !input.locUpdate)) return;
    if (!input.locUpdate && !input.sceneLocUpdates && !input.locUpdates) return;
    return completedCacheKey({...input, locUpdate: undefined, pendingChange: false,
        residentAnimations: undefined, locUpdates: undefined, sceneLocUpdates: undefined});
}

export function completedCacheKey(input) {
    if (completedExclusion(input)) return;
    // NPC templates are refreshed independently on every return. The current
    // minimap floor and uploaded texture subset do not identify all-plane geometry.
    return completedPrefix + JSON.stringify([input.square, gameCache.referenceHashes, TERRAIN_FORMAT, input.maxLevel,
        input.textureSize, [...input.textureIdIndexMap].sort(([a], [b]) => a - b),
        input.smoothTerrain, input.minimizeDrawCalls, !!input.hdMaterials, input.roofCutawayGeometry]);
}

// Grounding, bridge resolution, border heights and NPC grouping use these
// fields after installation. Only a later edit needs the full decoded source.
export function residentSquare({schema, revision, size, square, planes, terrainBorder, terrainBorderBridges, textureScrolls}) {
    return {compact: true, schema, revision, size, square, terrainBorder, terrainBorderBridges, textureScrolls,
        planes: planes.map(({heights, renderFlags}) => ({heights: Int32Array.from(heights), renderFlags}))};
}

function recordShape({data, reads, chunks, sceneryKey}) {
    return JSON.stringify([Object.keys(data), Object.keys(data.doors ?? {}), reads, data.iconReads, sceneryKey, chunks?.size, data.textures.map(([id]) => id),
        data.minimapIcons.map(icons => icons.length), data.animatedLocations?.length,
        data.nativeScenery?.vertices.length, data.doors?.nativeScenery?.vertices.length,
        data.nativeScenery?.faceBias?.length, data.doors?.nativeScenery?.faceBias?.length,
        data.sceneryTracks?.map(track => track.geometry?.faceBias?.length),
        data.terrainVertices.length, data.indices.length, data.drawRanges.length, data.terrainPickVertices.length]);
}

export function completedRecord(fields) {
    return {...fields, shape: recordShape(fields)};
}

function validMinimapWalls(walls) {
    if (!(walls instanceof Uint8Array) || walls.length % 4) return false;
    for (let i = 0; i < walls.length; i += 4) {
        const shape = walls[i + 2];
        if (walls[i] >= 64 || walls[i + 1] >= 64 || walls[i + 3] >= 24 ||
            (shape !== 0 && shape !== 2 && shape !== 3 && shape !== 9)) return false;
    }
    return true;
}

function validMinimapSprites(sprites) {
    if (!(sprites instanceof Int16Array) || sprites.length % 6) return false;
    for (let i = 5; i < sprites.length; i += 6) {
        if (sprites[i] < -3 || sprites[i] > 5) return false;
    }
    return true;
}

function validMinimapTerrain(data) {
    const grid = 64 * 64 * 2;
    if (!(data instanceof Uint32Array) || data.length < grid || (data.length - grid) % 3) return false;
    for (let i = 0; i < grid; i += 2) if ((data[i] >>> 24) >= 52) return false;
    for (let i = grid; i < data.length; i += 3) {
        if (data[i] >= 4096 || (data[i + 1] >>> 24) >= 52) return false;
    }
    return true;
}

export function validCompleted(entry, key, {square, textureSize}) {
    try {
        const {resident: r, data: d, reads, chunks} = entry;
        const four = (values, check) => Array.isArray(values) && values.length === 4 &&
            [0, 1, 2, 3].every(i => check(values[i], i));
        const validBias = mesh => mesh.faceBias === undefined ||
            (mesh.faceBias instanceof Int8Array && mesh.faceBias.length * 3 === mesh.vertices.length);
        const packed = mesh => !mesh || (mesh.vertices instanceof Uint32Array && validBias(mesh) &&
            mesh.indices instanceof Uint32Array && mesh.modelTextureData instanceof Uint16Array);
        return !d.farOnly && !r.farOnly && entry.key === key && entry.shape === recordShape(entry) && typeof entry.sceneryKey === "string" &&
            r.compact && r.schema === 5 && r.revision === gameCache.revision && r.size === 64 &&
            Array.isArray(r.square) && r.square.length === 2 && r.square[0] === square[0] && r.square[1] === square[1] &&
            !!r.textureScrolls && typeof r.textureScrolls === "object" &&
            four(r.planes, p => p.heights instanceof Int32Array && p.heights.length === 4096 && !!p.renderFlags) &&
            r.terrainBorder instanceof Int16Array && r.terrainBorder.length === 46208 &&
            r.terrainBorderBridges instanceof Uint8Array && r.terrainBorderBridges.length === 5776 &&
            Array.isArray(reads) && reads.every(([k, id, v]) => (k === 0 || k === 1) &&
                Number.isInteger(id) && id >= 0 && Number.isInteger(v)) &&
            d.heightMapTextureData instanceof Int16Array && d.heightMapTextureData.length === 46208 &&
            d.terrainVertices instanceof Uint32Array && d.indices instanceof Uint32Array &&
            d.terrainPickTileOffsets instanceof Uint32Array && d.terrainPickTileOffsets.length === 4097 &&
            d.terrainPickVertices instanceof Float32Array && d.terrainPickPlanes instanceof Uint8Array &&
            d.terrainPickVertices.length === d.terrainPickPlanes.length * 9 &&
            d.terrainPickTileOffsets[4096] === d.terrainPickPlanes.length &&
            Array.isArray(d.animatedLocations) && Array.isArray(d.drawRanges) &&
            d.drawRanges.every(range => Number.isFinite(range.offset) && Number.isFinite(range.elements)) &&
            packed(d.nativeScenery) && packed(d.doors?.nativeScenery) &&
            four(d.collisionDatas, c => c.sizeX === 76 && c.sizeY === 76 &&
                c.flags instanceof Int32Array && c.flags.length === 5776) &&
            [d.tileRenderFlags, d.bridgeSurfaceFlags, d.tilePresenceByLevel, d.objSurfaceHeights]
                .every(values => four(values, a => ArrayBuffer.isView(a) && a.length === 4096)) &&
            four(d.tileLocOffsetsByLevel, (offsets, i) => offsets instanceof Uint32Array && offsets.length === 4097 &&
                d.tileLocIdsByLevel[i] instanceof Int32Array && d.tileLocTypeRotByLevel[i] instanceof Uint8Array &&
                offsets[4096] === d.tileLocIdsByLevel[i].length && offsets[4096] === d.tileLocTypeRotByLevel[i].length) &&
            four(d.minimapIcons, icons => Array.isArray(icons) && icons.every(icon =>
                Number.isInteger(icon.spriteId) && Number.isInteger(icon.localX) && Number.isInteger(icon.localY))) &&
            d.minimapTerrain.some(Boolean) && d.minimapTerrain.every((tiles, i) => !tiles ||
                i < 4 && validMinimapTerrain(tiles) && Number.isFinite(d.minimapPalette[i]) &&
                validMinimapWalls(d.minimapLayers[i].walls) &&
                validMinimapSprites(d.minimapLayers[i].sprites)) &&
            d.textures.every(([id, levels]) => Number.isInteger(id) && levels.length === Math.log2(textureSize) + 1 &&
                levels.every((pixels, i) => pixels instanceof Uint8Array && pixels.length === (textureSize >> i) ** 2 * 4)) &&
            shouldStore(true, d) && (d.sceneryTracks ?? []).every(track => ArrayBuffer.isView(track.geometry?.vertices) &&
                validBias(track.geometry) && ArrayBuffer.isView(track.geometry.indices) && track.durations?.length) &&
            (!chunks || chunks instanceof Map && [...chunks.values()].every(({signature, fragment}) =>
                (typeof signature === "string" || signature instanceof Float64Array) &&
                fragment.vertices.buffer === d.nativeScenery.vertices.buffer &&
                fragment.faceBias?.buffer === d.nativeScenery.faceBias?.buffer &&
                fragment.indices.buffer === d.nativeScenery.indices.buffer));
    } catch {
        return false;
    }
}

const encoder = new TextEncoder();

export async function terrainCacheKey({ scene, level, layers, heights, scrollingLayers, source, textureSize, textures,
    minimizeDrawCalls, allPlanes, hdMaterials, roofCutawayGeometry, minimapVars }) {
    const textureLayers = [...layers].sort(([a], [b]) => a - b);
    const planeMode = allPlanes ? ["allPlanes"] : [];
    const roofMode = roofCutawayGeometry ? ["roofCutawayGeometry", 2] : [];
    const scrolling = [...scrollingLayers].sort((a, b) => a - b);
    if (source) {
        // Cache-backed source squares make their meshes and height borders reproducible.
        return terrainPrefix + JSON.stringify([textureSize, source.squares, allPlanes ? 0 : level,
            scene.smoothTerrain, source.variantKey, textureLayers, scrolling, !!minimizeDrawCalls, !!hdMaterials, ...planeMode, ...roofMode]);
    }
    const input = JSON.stringify([textureSize, textures, scene, level, minimapVars, textureLayers,
        [...heights].sort(([a], [b]) => a.localeCompare(b)), scrolling, !!minimizeDrawCalls, !!hdMaterials, ...planeMode, ...roofMode]);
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
                let blocked = false;
                request.onsuccess = () => {
                    if (blocked) {
                        request.result.close();
                        return;
                    }
                    request.result.onversionchange = () => {
                        request.result.close();
                        opening = undefined;
                    };
                    resolve(request.result);
                };
                request.onerror = () => reject(request.error);
                request.onblocked = () => {
                    blocked = true;
                    globalThis.sceneProbe?.count("storage.blocked");
                    resolve(undefined);
                };
            });
        }
        return opening;
    }

    let purged = false;

    async function readSquare(key, fragmentsOnly = false) {
        const layer = globalThis.sceneProbe && (fragmentsOnly ? "seed." : key.startsWith(sourcePrefix) ? "source." : "mesh.");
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
            // Older transformed tracks may use the parent flag or apply full slope to
            // weighted models. Static fragments and untransformed tracks remain valid.
            if (!fragmentsOnly && !entry?.weightedContours && entry?.data?.sceneryTracks?.some(
                track => !track.key.startsWith(`${track.locsAnimated[0].id},`))) return;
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

    async function writeSquare(key, entry, signal) {
        if (signal?.aborted) return;
        let cancel;
        const layer = globalThis.sceneProbe && (key.startsWith(sourcePrefix) ? "source." : "mesh.");
        const end = globalThis.sceneProbe?.span(layer + "write");
        globalThis.sceneProbe?.count(layer + "write.attempt");
        try {
            const db = await open();
            if (!db) {
                globalThis.sceneProbe?.count(layer + "disabled");
                return;
            }
            if (signal?.aborted) return;
            const tx = db.transaction(["meshes", "sizes"], "readwrite");
            cancel = () => {
                try { tx.abort(); } catch { /* Transaction already settled. */ }
            };
            signal?.addEventListener("abort", cancel, {once: true});
            const meshes = tx.objectStore("meshes"), sizes = tx.objectStore("sizes");
            // IndexedDB clones the full entry before any filtering or transfer.
            if (entry.data?.sceneryTracks?.length) entry = {...entry, weightedContours: true};
            meshes.put(entry, key);
            sizes.put({key, used: Date.now()});
            function drop(old) {
                globalThis.sceneProbe?.count(layer + (prefixes.some(prefix => old.startsWith(prefix)) ? "evictCapacityAttempt" : "purgeAttempt"));
                meshes.delete(old);
                sizes.delete(old);
            }
            if (!purged) {
                for (const old of await requestResult(sizes.getAllKeys())) {
                    if (typeof old === "string" && /^(square|terrain|completed):/.test(old) &&
                        !prefixes.some(prefix => old.startsWith(prefix))) drop(old);
                }
            }
            // Bound decoded sources separately from finished squares.
            const prefix = prefixes.find(prefix => key.startsWith(prefix)) ?? terrainPrefix;
            const range = IDBKeyRange.bound(prefix, prefix + "\uffff");
            const count = await requestResult(sizes.count(range));
            const excess = count - MAX_SQUARES;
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
            if (prefix === completedPrefix) globalThis.sceneProbe?.peak("storage.completedRecords", Math.min(count, MAX_SQUARES));
        } catch {
            // A quota error or disabled storage must not prevent rendering.
            cancel?.();
            globalThis.sceneProbe?.count(layer + (signal?.aborted ? "writeCancelled" : "writeFailed"));
        } finally {
            if (cancel) signal?.removeEventListener("abort", cancel);
            end?.();
        }
    }

    return {readSquare, writeSquare};
}
