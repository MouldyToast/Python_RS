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
        worker: createWorker(signal), pending: 0, actors: 0, posing: false,
    }));
    const owners = new Map();
    const poseConcurrency = Math.min(2, size);
    let poseJobs = 0;

    function availableWorker() {
        return workers.reduce((best, entry) => {
            if (entry.posing !== best.posing) return entry.posing ? best : entry;
            if (entry.pending !== best.pending) return entry.pending < best.pending ? entry : best;
            return entry.actors < best.actors ? entry : best;
        });
    }

    return {
        size,
        poseConcurrency,
        poseWorkerLoad(actor) {
            const owner = owners.get(actor);
            return owner && !owner.posing && poseJobs < poseConcurrency ? owner.pending : undefined;
        },
        async request(operation, payload, requestSignal) {
            requestSignal?.throwIfAborted();
            const actor = operation === "forget-actor" ? payload
                : operation === "player-animations" ? "player" : payload?.actor;
            let entry = owners.get(actor);
            if (operation === "forget-actor") {
                if (!entry) return;
                owners.delete(actor);
                entry.actors--;
            } else if (!entry) {
                entry = availableWorker();
                if (actor !== undefined) {
                    owners.set(actor, entry);
                    entry.actors++;
                }
            }
            const pose = operation === "npc-poses";
            if (pose) {
                entry.posing = true;
                poseJobs++;
            }
            entry.pending++;
            try {
                return await entry.worker.request(operation, payload, requestSignal);
            } finally {
                entry.pending--;
                if (pose) {
                    entry.posing = false;
                    poseJobs--;
                }
            }
        },
        dispose() {
            for (const { worker } of workers) worker.dispose();
            owners.clear();
        },
    };
}
