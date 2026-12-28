import { getWorkerPerformancePolicy } from "../performance/PerformancePolicy.js";
import { canUseSharedArrayBuffer } from "../Caches.js";

function spawnWorker(signal) {
    const worker = new Worker(new URL("./RenderDataWorker.js", import.meta.url), { type: "module" });
    const pending = new Map();
    let nextId = 0;
    let failure;
    worker.onmessage = ({ data: { id, error, result, probe } }) => {
        const request = pending.get(id);
        globalThis.sceneProbe?.reply(worker, id, result, probe, !request || request.cancelled);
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
        globalThis.sceneProbe?.stop(worker, error.name);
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
        request(operation, payload, requestSignal, rejectCaller) {
            if (failure) return Promise.reject(failure);
            if (requestSignal?.aborted) return Promise.reject(requestSignal.reason);
            return new Promise((resolve, reject) => {
                const id = ++nextId;
                const cleanup = () => requestSignal?.removeEventListener("abort", cancel);
                const cancel = () => {
                    // Reject the consumer immediately but keep this worker reserved
                    // until its cancelled build has unwound and acknowledged.
                    pending.get(id).cancelled = true;
                    cleanup();
                    globalThis.sceneProbe?.event("abort", {worker: globalThis.sceneProbe.workers.get(worker)?.worker, message: id});
                    worker.postMessage({ id, operation: "cancelLoad" });
                    (rejectCaller ?? reject)(requestSignal.reason);
                };
                globalThis.sceneProbe?.send(worker, id, operation, payload);
                worker.postMessage({ id, operation, payload });
                pending.set(id, { resolve, reject, cleanup });
                requestSignal?.addEventListener("abort", cancel, { once: true });
            });
        },
        dispose: abort,
    };
}

export class RenderDataWorkerPool {
    static create(size, signal = new AbortController().signal) {
        return new RenderDataWorkerPool(canUseSharedArrayBuffer() ? size : 1, signal);
    }

    constructor(size, signal, createWorker = spawnWorker) {
        this.size = size;
        this.workers = [];
        try {
            for (let i = 0; i < size; i++) this.workers.push({worker: createWorker(signal), pending: 0});
        } catch (error) {
            for (const {worker} of this.workers) worker.dispose();
            throw error;
        }
        this.signal = signal;
        this.onAbort = () => this.terminate();
        signal.addEventListener("abort", this.onAbort, {once: true});
        if (signal.aborted) this.terminate();
    }

    actors = new Map();
    queue = [];
    npcPoseWorkers = new Map();
    npcPoseRequests = new Set();
    npcPoseGeneration = 0;
    worldMapEpoch = 0;
    disposed = false;

    get npcPoseConcurrency() { return Math.max(1, Math.min(2, this.size)); }

    async runAll(task) {
        await Promise.all(this.workers.map(({worker}) => task(worker)));
    }

    initCache(cache, npcInstances = [], transparentTextureIds = [], configGroups, cacheFiles) {
        const worldMapEpoch = ++this.worldMapEpoch;
        this.npcPoseGeneration++;
        for (const cancel of this.npcPoseRequests) cancel();
        this.npcPoseWorkers.clear();
        this.actors.clear();
        for (const job of this.queue.splice(0)) {
            job.signal?.removeEventListener("abort", job.cancel);
            globalThis.sceneProbe?.cancel(job, "Cache replaced");
            job.reject(new DOMException("Cache replaced", "AbortError"));
        }
        const policy = getWorkerPerformancePolicy();
        globalThis.sceneProbe?.event("pool", {size: this.size, ...policy});
        return this.runAll(worker => Promise.all([
            worker.request("setPerformancePolicy", policy),
            worker.request("initCache", {cache, npcInstances, transparentTextureIds, configGroups, worldMapEpoch, cacheFiles}),
        ]));
    }

    setPaletteBrightness(gamma) {
        return this.runAll(worker => worker.request("setPaletteBrightness", gamma));
    }

    addCacheChunk(index, chunk) {
        if (this.disposed) return;
        void this.runAll(worker => worker.request("addCacheChunk", {index, chunk})).catch(() => {});
    }

    setVars(vars) {
        if (!this.disposed) return this.workers[0].worker.request("setVars", vars);
    }

    async loadWorldMapTile(input) {
        if (this.disposed) return;
        const epoch = this.worldMapEpoch;
        // Overlap geography and ground reads without creating a decoded cache on every worker.
        const tile = await this.workers[0].worker.request("loadWorldMapTile", {...input, epoch});
        if (!this.disposed && epoch === this.worldMapEpoch) return tile;
    }

    cancelWorldMapTiles() {
        if (this.disposed) return;
        void this.workers[0].worker.request("cancelWorldMapTiles", ++this.worldMapEpoch).catch(() => {});
    }

    setNpcInstances(instances) {
        const copy = Array.isArray(instances) ? instances.slice() : [];
        return this.runAll(worker => worker.request("setNpcInstances", copy));
    }

    scheduleWork() {
        if (this.disposed) return;
        for (const descriptor of this.workers) {
            if (descriptor.pending || this.npcPoseWorkers.has(descriptor)) continue;
            const pinned = this.queue.findIndex(job => job.worker === descriptor);
            let i = pinned >= 0 ? pinned : this.queue.findIndex(job => {
                if (job.worker) return false;
                const owner = this.actors.get(job.actor);
                return !owner || owner === descriptor;
            });
            if (i < 0) continue;
            // Re-rank waiting map snapshots only. Preserve the selected affinity
            // lane, actor ownership, pose reservations and FIFO ties.
            if (this.queue[i].priority) {
                const ranks = {head: 0, near: 1, requiredVisible: 2, optional: 3, offscreen: 4};
                let best = ranks[this.queue[i].priority()];
                for (let j = i + 1; best > 0 && j < this.queue.length; j++) {
                    const candidate = this.queue[j];
                    if (candidate.worker !== this.queue[i].worker || !candidate.priority) continue;
                    const rank = ranks[candidate.priority()];
                    if (rank < best) {
                        best = rank;
                        i = j;
                    }
                }
            }
            const [job] = this.queue.splice(i, 1);
            job.signal?.removeEventListener("abort", job.cancel);
            const {loader, input} = job;
            if (loader === "npc") this.actors.set(input.actor, descriptor);
            if (loader === "forget-actor") this.actors.delete(job.actor);
            descriptor.pending++;
            globalThis.sceneProbe?.dispatch(job);
            descriptor.worker.request("load", {loader, input}, job.signal, job.reject)
                .then(job.resolve, job.reject).finally(() => {
                    descriptor.pending--;
                    this.scheduleWork();
                });
        }
    }

    queueMinimap(input, level, signal) {
        return this.queueLoad("minimap", {...input, level}, signal);
    }

    queueLoad(loader, input, signal, priority) {
        if (this.disposed || signal?.aborted)
            return Promise.reject(signal?.reason ?? new DOMException("Scene closed", "AbortError"));
        const actor = loader === "forget-actor" ? input : input?.actor;
        // Full builds seed the same worker's chunks for the first loc update.
        const [mapX, mapY] = (loader === "map" ? input?.square : input?.scene?.square) ?? [];
        const worker = (loader === "terrain" || loader === "map") && Number.isInteger(mapX) && Number.isInteger(mapY) &&
            !input.worldEntity && !input.overrideRenderPos && !input.farOnly &&
            !input.instance && !input.doorOnly && input.locUpdate !== "door" && this.workers.length > 1
            ? this.workers[((mapX * 31 + mapY) >>> 0) % this.workers.length] : undefined;
        return new Promise((resolve, reject) => {
            const job = { loader, input, actor, worker, signal, resolve, reject, priority };
            globalThis.sceneProbe?.queue(job, this.queue.length);
            job.cancel = () => {
                this.queue.splice(this.queue.indexOf(job), 1);
                globalThis.sceneProbe?.cancel(job, "aborted");
                reject(signal.reason);
            };
            signal?.addEventListener("abort", job.cancel, {once: true});
            this.queue.push(job);
            this.scheduleWork();
        });
    }

    releasePoseWorker(descriptor, reservation) {
        if (this.npcPoseWorkers.get(descriptor) !== reservation) return;
        this.npcPoseWorkers.delete(descriptor);
        this.scheduleWork();
    }

    loadNpcPose(input, signal) {
        if (this.disposed || signal?.aborted) return Promise.resolve(undefined);
        if (this.npcPoseWorkers.size >= this.npcPoseConcurrency) {
            globalThis.sceneProbe?.count("pose.busy");
            return Promise.resolve({busy: true});
        }
        const available = this.workers.filter(w => !this.npcPoseWorkers.has(w));
        const descriptor = available.find(w => !w.pending) ?? available[0];
        const reservation = {};
        this.npcPoseWorkers.set(descriptor, reservation);
        const generation = this.npcPoseGeneration;
        return new Promise((resolve, reject) => {
            const endPose = globalThis.sceneProbe?.span("poseWait");
            const cancel = () => finish(undefined);
            const timeout = setTimeout(cancel, 3000);
            const cleanup = () => {
                if (endPose && this.npcPoseRequests.has(cancel)) endPose();
                clearTimeout(timeout);
                signal?.removeEventListener("abort", cancel);
                this.npcPoseRequests.delete(cancel);
            };
            const finish = result => { cleanup(); resolve(result); };
            this.npcPoseRequests.add(cancel);
            signal?.addEventListener("abort", cancel, {once: true});
            descriptor.worker.request("loadNpcPose", input).then(
                result => finish(generation === this.npcPoseGeneration ? result : undefined),
                error => { cleanup(); reject(error); }
            ).finally(() => this.releasePoseWorker(descriptor, reservation));
        });
    }

    terminate() {
        if (this.disposed) return;
        this.disposed = true;
        this.signal.removeEventListener("abort", this.onAbort);
        this.npcPoseGeneration++;
        for (const cancel of this.npcPoseRequests) cancel();
        for (const job of this.queue.splice(0)) {
            job.signal?.removeEventListener("abort", job.cancel);
            globalThis.sceneProbe?.cancel(job, "Scene closed");
            job.reject(new DOMException("Scene closed", "AbortError"));
        }
        for (const {worker} of this.workers) worker.dispose();
        this.actors.clear();
        this.npcPoseWorkers.clear();
    }
}
