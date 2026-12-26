import { getPerformancePolicy } from "../../game/performance/PerformancePolicy.js";
import { WebGLMapSquare } from "../WebGLMapSquare.js";

export function cancelPendingMapUploads(host) {
    for (const next of [...host.mapsToLoad.splice(0), ...host.pendingStreamMaps.splice(0)]) {
        WebGLMapSquare.cancelPreparedLoad(next.data);
        next.resolve(false);
    }
}

export async function queueStreamMapData(host, data, current, mapId, apply, {instance = false, onQueued} = {}) {
    if (!current()) return false;
    const queued = Promise.withResolvers();
    const pending = instance ? host.mapsToLoad : host.pendingStreamMaps;
    globalThis.sceneProbe?.upload(data, "uploadQueue", {depth: pending.length, instance});
    pending.push({data, mapId, current, apply, resolve: queued.resolve, reject: queued.reject});
    onQueued?.();
    host.scheduleDraw();
    return queued.promise;
}

// MapManager carries still-needed jobs across grid revisions. Recheck each
// job's signal here before allocating buffers, including during frame holds.
export function applyReadyStreamGenerationBatch(host) {
    const pending = host.pendingStreamMaps;
    if (!pending.length) return 0;
    for (let i = pending.length - 1; i >= 0; i--) {
        const next = pending[i];
        if (next.current()) continue;
        pending.splice(i, 1);
        WebGLMapSquare.cancelPreparedLoad(next.data);
        next.resolve(false);
    }
    const order = host.mapManager.getGridMapIdsSnapshot();
    const first = host.mapManager.foreground?.length === 0 ? undefined : order[0];
    const playerChunkReady = first === undefined || host.mapManager.isStreamMapReady(first) ||
        pending.some(next => next.mapId === first);
    if (!playerChunkReady) {
        globalThis.sceneProbe?.blocked?.(host.mapManager, pending, first);
        return 0;
    }
    const startedAt = performance.now();
    let applied = 0;
    if (pending.length > 1) {
        const rank = new Map(order.map((id, i) => [id, i]));
        pending.sort((a, b) => (rank.get(a.mapId) ?? order.length) - (rank.get(b.mapId) ?? order.length));
    }
    while (pending.length) {
        if (applied && (getPerformancePolicy().oneMapSquarePerFrame || performance.now() - startedAt >= 4)) break;
        if (pending.length > 1) globalThis.sceneProbe?.blocked?.(host.mapManager, pending, first, pending[0]);
        const next = takePreparedQueuedMap(host, pending);
        if (!next || !applyQueuedMap(next)) break;
        applied++;
    }
    if (pending.length) host.scheduleDraw();
    return applied;
}

export function takePreparedQueuedMap(host, pending = host.mapsToLoad) {
    while (pending.length) {
        const next = pending[0];
        if (!next.current()) {
            pending.shift();
            WebGLMapSquare.cancelPreparedLoad(next.data);
            next.resolve(false);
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
        const start = globalThis.sceneProbe && performance.now();
        next.apply();
        globalThis.sceneProbe?.upload(next.data, "applied", {ms: performance.now() - start});
        next.resolve(true);
        return true;
    } catch (error) {
        next.reject(error);
        return false;
    }
}
