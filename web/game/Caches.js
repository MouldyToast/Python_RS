import gameCache from "../game-cache.json" with { type: "json" };
import { isIos, isSafari } from "../common/utils/DeviceUtil.js";
import { getPerformancePolicy } from "./performance/PerformancePolicy.js";
import { CacheFiles, openCache } from "../rs/cache/CacheFiles.js";
import { CacheIndex } from "../rs/cache/CacheIndex.js";
import { IndexType } from "../rs/cache/IndexType.js";
import { validatePartialContentResponse } from "../rs/cache/js5/HttpRange.js";
import { Js5Persistence } from "../rs/cache/js5/Js5Persistence.js";
import { PresenceBitset } from "../rs/cache/js5/PresenceBitset.js";
import { Sector } from "../rs/cache/store/Sector.js";
import { SectorCluster } from "../rs/cache/store/SectorCluster.js";
import { SparseDat2 } from "../rs/cache/store/SparseDat2.js";
import { SparseMemoryStore, computeIndexRegion } from "../rs/cache/store/SparseMemoryStore.js";

export function canUseSharedArrayBuffer() {
    if (isSafari || isIos) return false;
    return typeof SharedArrayBuffer !== "undefined" && globalThis.crossOriginIsolated === true;
}

export async function loadClientManifest(origin = "", signal) {
    const response = await fetch(`${origin}/scene/manifest.json?indices`, {signal});
    if (!response.ok) throw new Error("Scene assets are unavailable.");
    const manifest = await response.json();
    if (manifest.schema !== 5 || manifest.revision !== gameCache.revision || manifest.cache !== gameCache.cache) {
        throw new Error(`Scene assets must use revision ${gameCache.revision}, OpenRS2 cache ${gameCache.cache}.`);
    }
    return manifest;
}

// Sparse DAT2 startup follows RSPSApp/tsps. See web/runelite/LICENSE-TSPS.
const sparsePersistenceByCache = new WeakMap();
const sparsePrefetchByCache = new WeakMap();

export function getSparsePersistence(cache) {
    return cache && sparsePersistenceByCache.get(cache);
}

export function startSparsePrefetch(cache) {
    const start = cache && sparsePrefetchByCache.get(cache);
    if (!start) return;
    sparsePrefetchByCache.delete(cache);
    start();
}

export async function loadCacheFilesAuto(signal, origin = globalThis.location?.origin ?? "") {
    const manifest = await loadClientManifest(origin, signal);
    if (manifest.source === "cache") {
        try {
            const loaded = await loadCacheFilesSparse(manifest, origin, signal);
            if (loaded) return loaded;
        } catch (error) {
            if (signal?.aborted) throw error;
            console.warn("[js5] Sparse cache load failed, using the cache group source:", error);
        }
    }
    return {manifest};
}

function getDeferredIndexIds() {
    return [
        IndexType.DAT2.animations, IndexType.DAT2.soundEffects, IndexType.DAT2.musicTracks,
        IndexType.DAT2.models, IndexType.DAT2.musicSamples, IndexType.OSRS.worldMapGeography,
        IndexType.OSRS.worldMapGround, IndexType.OSRS.animKeyFrames,
    ];
}

function getPrefetchIndexIds() {
    return [IndexType.DAT2.models, IndexType.DAT2.animations];
}

function mergeSectorRuns(runs, gapTolerance = 16) {
    const merged = [];
    for (const run of runs.sort((a, b) => a.start - b.start)) {
        const last = merged.at(-1);
        if (last && run.start <= last.end + gapTolerance) last.end = Math.max(last.end, run.end);
        else merged.push({...run});
    }
    return merged;
}

function subtractPresentSectors(runs, presence) {
    const missing = [];
    for (const run of runs) {
        let subStart = -1;
        for (let sector = run.start; sector <= run.end; sector++) {
            const absent = sector < run.end && !presence.hasSectors(sector, 1);
            if (absent && subStart < 0) subStart = sector;
            else if (!absent && subStart >= 0) {
                missing.push({start: subStart, end: sector});
                subStart = -1;
            }
        }
    }
    return missing;
}

async function fetchRangeStreaming(url, startByte, endByte, dat2, dat2Version, signal) {
    const response = await fetch(url, {headers: {Range: `bytes=${startByte}-${endByte - 1}`}, signal});
    try {
        validatePartialContentResponse(response, startByte, endByte, url, dat2.byteLength, dat2Version);
    } catch (error) {
        await response.body?.cancel();
        throw error;
    }
    let offset = startByte;
    if (response.body) {
        const reader = response.body.getReader();
        for (let part = await reader.read(); !part.done; part = await reader.read()) {
            if (offset + part.value.byteLength > endByte) {
                await reader.cancel();
                throw new Error(`Oversized range response for ${url}`);
            }
            dat2.write(offset, part.value);
            offset += part.value.byteLength;
        }
    }
    if (offset !== endByte) throw new Error(`Truncated range response for ${url}`);
}

const PREFETCH_CHUNK_SECTORS = Math.ceil(512 * 1024 / Sector.SIZE);

async function prefetchIndexRegions(sparse, persistence, idxDatas, indexIds, signal) {
    const {dat2, dat2Url, dat2Version, presenceBits} = sparse;
    const totalSectors = Math.ceil(dat2.byteLength / Sector.SIZE);
    const presence = new PresenceBitset(presenceBits);
    const runs = indexIds.map(id => idxDatas.get(id)).filter(Boolean).map(computeIndexRegion)
        .filter(region => region && region.endSector <= totalSectors)
        .map(region => ({start: region.startSector, end: region.endSector}));
    for (const run of mergeSectorRuns(runs)) {
        for (let start = run.start; start < run.end; start += PREFETCH_CHUNK_SECTORS) {
            if (signal?.aborted) return;
            const end = Math.min(start + PREFETCH_CHUNK_SECTORS, run.end);
            if (presence.hasSectors(start, end - start)) continue;
            const startByte = start * Sector.SIZE;
            const endByte = Math.min(end * Sector.SIZE, dat2.byteLength);
            await fetchRangeStreaming(dat2Url, startByte, endByte, dat2, dat2Version, signal);
            presence.markSectors(start, end - start);
            persistence.queue(startByte, endByte - startByte);
        }
    }
}

async function loadCacheFilesSparse(manifest, origin, signal) {
    const cachePath = `${origin}/scene/cache/${manifest.cache}/`;
    const dat2Url = cachePath + CacheFiles.DAT2_FILE_NAME;
    const shared = canUseSharedArrayBuffer();
    const metaData = await CacheFiles.fetchSingleIndex(cachePath, CacheIndex.META_INDEX_ID, shared, signal);
    if (!metaData) return;
    const metaBytes = new Uint8Array(metaData);
    const indexIds = [];
    for (let id = 0; id < Math.floor(metaBytes.length / SectorCluster.SIZE); id++) {
        const offset = id * SectorCluster.SIZE;
        const size = (metaBytes[offset] << 16) | (metaBytes[offset + 1] << 8) | metaBytes[offset + 2];
        const sector = (metaBytes[offset + 3] << 16) | (metaBytes[offset + 4] << 8) | metaBytes[offset + 5];
        if (size && sector) indexIds.push(id);
    }
    const idxDatas = new Map(await Promise.all(indexIds.map(async id => [
        id, await CacheFiles.fetchSingleIndex(cachePath, id, shared, signal),
    ])));
    if ([...idxDatas.values()].some(data => !data)) return;

    const probe = await fetch(dat2Url, {headers: {Range: "bytes=0-0"}, signal});
    let total;
    try {
        total = validatePartialContentResponse(probe, 0, 1, dat2Url).total;
    } finally {
        await probe.body?.cancel();
    }
    const dat2Version = probe.headers.get("ETag");
    if (!total || !dat2Version) return;

    const files = new CacheFiles(new Map([
        [CacheFiles.META_FILE_NAME, metaData],
        ...[...idxDatas].map(([id, data]) => [CacheFiles.INDEX_FILE_PREFIX + id, data]),
    ]));
    const dat2 = new SparseDat2(total, shared);
    const totalSectors = Math.ceil(total / Sector.SIZE);
    const presence = PresenceBitset.forSectorCount(totalSectors, shared);
    const store = SparseMemoryStore.fromSparseFiles(files, presence, dat2);
    const policy = getPerformancePolicy();
    // Scope stored byte offsets to this file identity, including across tabs during a repack.
    const cacheName = `r${manifest.revision}-${manifest.cache}-${total}-${dat2Version}`;
    if (policy.cacheFullDat2 && await Js5Persistence.hasFullDat2(cacheName, dat2Url)) {
        const cache = await openCache(cacheName);
        const response = await cache.match(dat2Url);
        const full = await response?.arrayBuffer();
        if (full?.byteLength === total) {
            let buffer = full;
            if (shared) {
                buffer = new SharedArrayBuffer(total);
                new Uint8Array(buffer).set(new Uint8Array(full));
            }
            files.files.set(CacheFiles.DAT2_FILE_NAME, buffer);
            return {manifest, files};
        }
    }
    const persistence = new Js5Persistence(cacheName, dat2Url, dat2);
    if (policy.cacheRestore) await persistence.restore((offset, bytes) => store.applyRange(offset, bytes));

    const deferred = new Set(getDeferredIndexIds());
    const eager = [metaData, ...[...idxDatas].filter(([id]) => !deferred.has(id)).map(([, data]) => data)];
    const regions = eager.map(computeIndexRegion).filter(region => region && region.endSector <= totalSectors)
        .map(region => ({start: region.startSector, end: region.endSector}));
    for (const {start, end} of subtractPresentSectors(mergeSectorRuns(regions), presence)) {
        const startByte = start * Sector.SIZE;
        const endByte = Math.min(end * Sector.SIZE, total);
        const stored = policy.cacheRestore ? undefined : await persistence.read(startByte, endByte - startByte);
        if (stored) store.applyRange(startByte, stored);
        else {
            await fetchRangeStreaming(dat2Url, startByte, endByte, dat2, dat2Version, signal);
            presence.markSectors(start, end - start);
            persistence.queue(startByte, endByte - startByte);
        }
    }
    void persistence.flush();

    const sparse = {
        dat2, dat2Url, dat2Version, cacheName, presenceBits: presence.bits,
        fetchChannel: shared && typeof BroadcastChannel !== "undefined"
            ? `rsps-js5-${Math.random().toString(36).slice(2)}` : undefined,
    };
    const loaded = {manifest, files, sparse};
    sparsePersistenceByCache.set(loaded, persistence);
    if (policy.cachePrefetch && new URLSearchParams(globalThis.location?.search).get("noPrefetch") !== "1") {
        sparsePrefetchByCache.set(loaded, () => {
            void prefetchIndexRegions(sparse, persistence, idxDatas, getPrefetchIndexIds(), signal)
                .catch(error => { if (!signal?.aborted) console.warn("[js5] Background prefetch failed:", error); });
        });
    }
    return loaded;
}
