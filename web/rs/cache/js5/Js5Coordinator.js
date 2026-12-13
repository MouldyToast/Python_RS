// Adapted from RSPSApp/tsps (BSD-2-Clause). See web/runelite/LICENSE-TSPS.
export function isJs5CoordinatorMessage(value) {
    const message = value;
    return !!message && (message.type === "request" || message.type === "complete" || message.type === "failed") && Number.isInteger(message.indexId) && Number.isInteger(message.archiveId);
}
export class WorkerJs5Coordinator {
    store;
    static REQUEST_TIMEOUT_MS = 30000;
    pending = new Map();
    channel;
    constructor(store, channelName) {
        this.store = store;
        this.channel = new BroadcastChannel(channelName);
        this.channel.onmessage = ({ data }) => {
            if (!isJs5CoordinatorMessage(data) || data.type === "request") return;
            const key = `${data.indexId}:${data.archiveId}`;
            const pending = this.pending.get(key);
            if (!pending) return;
            if (data.type === "failed") {
                this.finishRequest(key, new Error(data.error ?? "central JS5 fetch failed"));
                return;
            }
            if (data.override instanceof Int8Array) {
                this.store.setOverride(data.indexId, data.archiveId, data.override);
            }
            if (this.store.isGroupPresent(data.indexId, data.archiveId)) {
                this.finishRequest(key);
            }
        };
        store.onMiss = (span) => {
            void this.requestGroup(span.indexId, span.archiveId);
        };
    }
    requestGroup(indexId, archiveId) {
        if (this.store.isGroupPresent(indexId, archiveId)) return Promise.resolve();
        const key = `${indexId}:${archiveId}`;
        const existing = this.pending.get(key);
        if (existing) return existing.promise;
        let resolvePending;
        let rejectPending;
        const promise = new Promise((resolve, reject) => {
            resolvePending = resolve;
            rejectPending = reject;
        });
        promise.catch(() => {});
        const timeout = setTimeout(() => {
            const error = this.store.isGroupPresent(indexId, archiveId) ? undefined : new Error(`JS5 coordinator request ${key} timed out`);
            this.finishRequest(key, error);
        }, WorkerJs5Coordinator.REQUEST_TIMEOUT_MS);
        this.pending.set(key, {
            promise,
            resolve: resolvePending,
            reject: rejectPending,
            timeout
        });
        this.channel.postMessage({
            type: "request",
            indexId,
            archiveId
        });
        return promise;
    }
    recheck() {
        for (const key of this.pending.keys()) {
            const [indexId, archiveId] = key.split(":").map(Number);
            if (!this.store.isGroupPresent(indexId, archiveId)) continue;
            this.finishRequest(key);
        }
    }
    finishRequest(key, error) {
        const pending = this.pending.get(key);
        if (!pending) return;
        this.pending.delete(key);
        clearTimeout(pending.timeout);
        if (error) pending.reject(error);
        else pending.resolve();
    }
    close() {
        this.channel.close();
        for (const key of this.pending.keys()) this.finishRequest(key, new Error("Cache replaced"));
    }
}
