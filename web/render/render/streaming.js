import { getPerformancePolicy } from "../../game/performance/PerformancePolicy.js";
import { WebGLMapSquare } from "../WebGLMapSquare.js";

export function cancelPendingMapUploads(host) {
    for (const next of host.mapsToLoad.splice(0)) {
        WebGLMapSquare.cancelPreparedLoad(next.data);
        next.resolve(false);
    }
}

export async function queueStreamMapData(host, data, current, mapId, apply) {
    if (!current()) return false;
    const queued = Promise.withResolvers();
    host.mapsToLoad.push({data, mapId, current, apply, resolve: queued.resolve, reject: queued.reject});
    host.scheduleDraw();
    return queued.promise;
}

// MapManager carries still-needed jobs across grid revisions. Recheck each
// job's signal here before allocating buffers, including during frame holds.
export function applyReadyStreamGenerationBatch(host) {
    const pending = host.mapsToLoad;
    if (!pending.length) return 0;
    const startedAt = performance.now();
    let applied = 0;
    if (pending.length > 1) {
        const order = host.mapManager.getGridMapIdsSnapshot();
        const rank = new Map(order.map((id, i) => [id, i]));
        pending.sort((a, b) => (rank.get(a.mapId) ?? order.length) - (rank.get(b.mapId) ?? order.length));
    }
    while (pending.length) {
        const next = pending[0];
        if (!next.current()) {
            pending.shift();
            WebGLMapSquare.cancelPreparedLoad(next.data);
            next.resolve(false);
            continue;
        }
        if (applied && (getPerformancePolicy().oneMapSquarePerFrame || performance.now() - startedAt >= 4)) break;
        try {
            if (!WebGLMapSquare.prepareLoad(host, next.data)) break;
        } catch (error) {
            pending.shift();
            next.reject(error);
            break;
        }
        pending.shift();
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
    if (pending.length) host.scheduleDraw();
    return applied;
}
