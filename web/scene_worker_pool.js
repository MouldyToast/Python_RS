function sceneWorker(signal) {
    const worker = new Worker(new URL("./scene_worker.js", import.meta.url), { type: "module" });
    const pending = new Map();
    let nextId = 0;
    let failure;
    worker.onmessage = ({ data: { id, error, result } }) => {
        const request = pending.get(id);
        if (!request) return;
        pending.delete(id);
        request.cleanup();
        if (error) request.reject(new Error(error));
        else request.resolve(result);
    };
    function stop(error) {
        if (failure) return;
        failure = error;
        signal.removeEventListener("abort", abort);
        worker.terminate();
        for (const request of pending.values()) {
            request.cleanup();
            request.reject(error);
        }
        pending.clear();
    }
    const abort = () => stop(new DOMException("Scene closed", "AbortError"));
    worker.onerror = event => stop(new Error(event.message || "Scene worker failed."));
    signal.addEventListener("abort", abort, { once: true });
    if (signal.aborted) abort();
    return {
        request(operation, payload, requestSignal) {
            if (failure) return Promise.reject(failure);
            if (requestSignal?.aborted) return Promise.reject(requestSignal.reason);
            return new Promise((resolve, reject) => {
                const id = ++nextId;
                const cleanup = () => requestSignal?.removeEventListener("abort", cancel);
                const cancel = () => {
                    pending.delete(id);
                    cleanup();
                    worker.postMessage({ id, operation: "cancel" });
                    reject(requestSignal.reason);
                };
                worker.postMessage({ id, operation, payload });
                pending.set(id, { resolve, reject, cleanup });
                requestSignal?.addEventListener("abort", cancel, { once: true });
            });
        },
        dispose: abort,
    };
}

export function sceneWorkerPool(signal, size, createWorker = sceneWorker) {
    const workers = Array.from({ length: size }, () => ({
        worker: createWorker(signal), pending: 0,
    }));
    const actors = new Set();
    // Actor jobs share worker-local model data and must stay off long terrain builds.
    const actorWorker = workers.at(-1);
    const mapWorkers = size > 1 ? workers.slice(0, -1) : workers;
    const poseConcurrency = 1;
    let poseJobs = 0;

    function availableWorker() {
        return mapWorkers.reduce((best, entry) => entry.pending < best.pending ? entry : best);
    }

    return {
        mapWorkerCount: mapWorkers.length,
        poseConcurrency,
        poseWorkerLoad(actor) {
            return actors.has(actor) && poseJobs < poseConcurrency ? actorWorker.pending : undefined;
        },
        async request(operation, payload, requestSignal) {
            requestSignal?.throwIfAborted();
            const actor = operation === "forget-actor" ? payload
                : operation === "player-animations" ? "player" : payload?.actor;
            if (operation === "forget-actor") {
                if (!actors.delete(actor)) return;
            } else if (actor !== undefined) {
                actors.add(actor);
            }
            const entry = actor === undefined ? availableWorker() : actorWorker;
            const pose = operation === "npc-poses";
            if (pose) poseJobs++;
            entry.pending++;
            try {
                return await entry.worker.request(operation, payload, requestSignal);
            } finally {
                entry.pending--;
                if (pose) poseJobs--;
            }
        },
        dispose() {
            for (const { worker } of workers) worker.dispose();
            actors.clear();
        },
    };
}
