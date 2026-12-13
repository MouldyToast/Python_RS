import { getPerformancePolicy } from "../../game/performance/PerformancePolicy.js";
import { WebGLMapSquare } from "../WebGLMapSquare.js";

export function cancelPendingMapUploads(host) {
    for (const next of host.mapsToLoad.splice(0)) {
        WebGLMapSquare.cancelPreparedLoad(next.data);
        next.resolve(false);
    }
}

export async function queueStreamMapData(host, data, current, mapId, apply, {instance = false, onQueued} = {}) {
    if (!current()) return false;
    const queued = Promise.withResolvers();
    host.mapsToLoad.push({data, mapId, instance, current, apply, resolve: queued.resolve, reject: queued.reject});
    onQueued?.();
    host.scheduleDraw();
    return queued.promise;
}

// MapManager carries still-needed jobs across grid revisions. Recheck each
// job's signal here before allocating buffers, including during frame holds.
export function applyReadyStreamGenerationBatch(host) {
    const pending = host.mapsToLoad;
    if (!pending.length) return 0;
    for (let i = pending.length - 1; i >= 0; i--) {
        const next = pending[i];
        if (next.current()) continue;
        pending.splice(i, 1);
        WebGLMapSquare.cancelPreparedLoad(next.data);
        next.resolve(false);
    }
    const order = host.mapManager.getGridMapIdsSnapshot();
    const first = order[0];
    const playerChunkReady = first === undefined || host.mapManager.isStreamMapReady(first) ||
        pending.some(next => !next.instance && next.mapId === first);
    const startedAt = performance.now();
    let applied = 0;
    if (pending.length > 1) {
        const rank = new Map(order.map((id, i) => [id, i]));
        pending.sort((a, b) => Number(a.instance) - Number(b.instance) ||
            (rank.get(a.mapId) ?? order.length) - (rank.get(b.mapId) ?? order.length));
    }
    for (let i = 0; i < pending.length;) {
        const next = pending[i];
        if (!next.current()) {
            pending.splice(i, 1);
            WebGLMapSquare.cancelPreparedLoad(next.data);
            next.resolve(false);
            continue;
        }
        if (!playerChunkReady && !next.instance) {
            i++;
            continue;
        }
        if (applied && (getPerformancePolicy().oneMapSquarePerFrame || performance.now() - startedAt >= 4)) break;
        try {
            if (!WebGLMapSquare.prepareLoad(host, next.data)) break;
        } catch (error) {
            pending.splice(i, 1);
            next.reject(error);
            break;
        }
        pending.splice(i, 1);
        try {
            // Include buffer creation, animation setup and publication in the budget.
            next.apply();
            applied++;
            next.resolve(true);
        } catch (error) {
            next.reject(error);
            break;
        }
    }
    if (pending.some(next => playerChunkReady || next.instance)) host.scheduleDraw();
    return applied;
}
