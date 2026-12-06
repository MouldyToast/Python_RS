import { WebGLMapSquare } from "../WebGLMapSquare.js";

export function takePreparedQueuedMap(host) {
    const next = host.mapsToLoad[0];
    if (!next) return;
    if (!next.current()) {
        WebGLMapSquare.cancelPreparedLoad(next.data);
    } else if (!WebGLMapSquare.prepareLoad(host, next.data)) {
        return;
    }
    return host.mapsToLoad.shift();
}

export function cancelPendingMapUploads(host) {
    for (const next of host.mapsToLoad.splice(0)) {
        WebGLMapSquare.cancelPreparedLoad(next.data);
        next.resolve();
    }
}

export async function queueStreamMapData(host, data, current, playerChunkReady) {
    if (!await playerChunkReady || !current()) return false;
    const queued = Promise.withResolvers();
    host.mapsToLoad.push({ data, current, resolve: queued.resolve, reject: queued.reject });
    if (!host.preparingUploads) void prepareQueuedMaps(host);
    return queued.promise;
}

async function prepareQueuedMaps(host) {
    host.preparingUploads = true;
    try {
        while (host.mapsToLoad.length) {
            await host.nextUpload();
            try {
                const next = takePreparedQueuedMap(host);
                if (next) next.resolve(next.current());
            } catch (error) {
                host.mapsToLoad.shift().reject(error);
            }
        }
    } finally {
        host.preparingUploads = false;
    }
}
