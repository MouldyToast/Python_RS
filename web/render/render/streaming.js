// Adapted from TSPS client/render/render/streaming.ts. See web/runelite/LICENSE-TSPS.
import { getPerformancePolicy } from "../../game/performance/PerformancePolicy.js";
import { WebGLMapSquare } from "../WebGLMapSquare.js";
import { getMapSquareId } from "../../rs/map/MapFileIndex.js";

export function discardQueuedMap(next) {
    WebGLMapSquare.cancelPreparedLoad(next.data);
    next.resolve(false);
}

export function discardStreamMap(host, mapX, mapY) {
    const id = getMapSquareId(mapX, mapY);
    let discarded = false;
    for (const [generation, batch] of host?.pendingStreamMapsByGeneration ?? []) {
        const next = batch.get(id);
        if (!next) continue;
        batch.delete(id);
        if (!batch.size) host.pendingStreamMapsByGeneration.delete(generation);
        discardQueuedMap(next);
        discarded = true;
    }
    return discarded;
}

export function cancelPendingMapUploads(host) {
    for (const next of host.mapsToLoad.splice(0)) discardQueuedMap(next);
    for (const batch of host.pendingStreamMapsByGeneration?.values() ?? []) {
        for (const next of batch.values()) discardQueuedMap(next);
    }
    host.pendingStreamMapsByGeneration?.clear();
    host.observedGridRevision = undefined;
    host.activeStreamGeneration = 0;
    host.activeStreamExpectedMapIds?.clear();
}

export function syncStreamGenerationFromMapManager(host) {
    const manager = host.mapManager;
    const revision = manager.gridRevision ?? 0;
    const generations = host.pendingStreamMapsByGeneration ??= new Map();
    if (revision !== host.observedGridRevision) {
        host.observedGridRevision = revision;
        host.activeStreamGeneration = revision;
        host.activeStreamExpectedMapIds = new Set(manager.getGridMapIdsSnapshot());
        const active = generations.get(revision) ?? new Map();
        for (const [generation, batch] of generations) {
            if (generation >= revision) continue;
            for (const [id, next] of batch) {
                if (!host.activeStreamExpectedMapIds.has(id) || active.has(id) || !next.current()) discardQueuedMap(next);
                else active.set(id, next);
            }
            generations.delete(generation);
        }
        if (active.size) generations.set(revision, active);
    }
    return generations.get(revision);
}

export async function queueStreamMapData(host, data, current, mapId, apply, {instance = false, onQueued} = {}) {
    if (!current()) return false;
    const queued = Promise.withResolvers();
    const next = {data, mapId, current, apply, resolve: queued.resolve, reject: queued.reject};
    if (instance) {
        host.mapsToLoad.push(next);
        globalThis.sceneProbe?.upload(data, "uploadQueue", {depth: host.mapsToLoad.length, instance});
    } else {
        const batch = syncStreamGenerationFromMapManager(host) ?? new Map();
        if (host.mapManager.gridRevision && !host.activeStreamExpectedMapIds.has(mapId)) return false;
        const previous = batch.get(mapId);
        if (previous) discardQueuedMap(previous);
        batch.set(mapId, next);
        host.pendingStreamMapsByGeneration.set(host.activeStreamGeneration, batch);
        globalThis.sceneProbe?.upload(data, "uploadQueue", {depth: batch.size, instance});
    }
    onQueued?.();
    host.scheduleDraw();
    return queued.promise;
}

export function applyReadyStreamGenerationBatch(host) {
    const manager = host.mapManager;
    if (!host.pendingStreamMapsByGeneration?.size) return 0;
    const pending = syncStreamGenerationFromMapManager(host);
    if (!pending?.size) return 0;
    for (const [id, next] of pending) {
        if (next.current()) continue;
        pending.delete(id);
        discardQueuedMap(next);
    }
    if (!pending.size) {
        host.pendingStreamMapsByGeneration.delete(host.activeStreamGeneration);
        return 0;
    }
    const order = manager.getGridMapIdsSnapshot();
    const first = manager.foreground?.length === 0 ? undefined : order[0];
    if (first !== undefined && !manager.isStreamMapReady(first) && !pending.has(first)) {
        globalThis.sceneProbe?.blocked?.(manager, [...pending.values()], first);
        return 0;
    }
    const startedAt = performance.now();
    let applied = 0;
    for (const id of order.length ? order : pending.keys()) {
        const next = pending.get(id);
        if (!next) continue;
        if (applied && (getPerformancePolicy().oneMapSquarePerFrame || performance.now() - startedAt >= 4)) break;
        if (pending.size > 1) globalThis.sceneProbe?.blocked?.(manager, [...pending.values()], first, next);
        try {
            const key = `${id >> 8},${id & 255}`;
            if (!manager.client?.worldRenderer?.pendingLocUpdates?.has(key) &&
                !WebGLMapSquare.prepareLoad(host, next.data)) break;
        } catch (error) {
            pending.delete(id);
            next.reject(error);
            break;
        }
        pending.delete(id);
        if (applyQueuedMap(next)) applied++;
    }
    if (pending.size) host.scheduleDraw();
    else host.pendingStreamMapsByGeneration.delete(host.activeStreamGeneration);
    return applied;
}

export function takePreparedQueuedMap(host) {
    const pending = host.mapsToLoad;
    while (pending.length) {
        const next = pending[0];
        // A batch is consumed contiguously by the frame, including invalid members.
        if (next.batchId !== undefined) return pending.shift();
        if (!next.current()) {
            discardQueuedMap(pending.shift());
            continue;
        }
        try {
            if (WebGLMapSquare.prepareLoad(host, next.data)) return pending.shift();
        } catch (error) {
            pending.shift();
            next.reject(error);
        }
        break;
    }
}

export function applyQueuedMap(next) {
    try {
        if (!next.current()) {
            discardQueuedMap(next);
            return false;
        }
        const start = globalThis.sceneProbe && performance.now();
        const installed = next.apply();
        globalThis.sceneProbe?.upload(next.data, "applied", {ms: performance.now() - start});
        next.resolve(installed instanceof Promise ? installed : installed !== false);
        return installed !== false;
    } catch (error) {
        WebGLMapSquare.cancelPreparedLoad(next.data);
        next.reject(error);
        return false;
    }
}
