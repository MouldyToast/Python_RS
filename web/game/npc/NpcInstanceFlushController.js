// Keep one worker update in flight. A later packet replaces the pending snapshot.
export class NpcInstanceFlushController {
    constructor(workerPool) {
        this.workerPool = workerPool;
        this.closed = false;
        this.pending = undefined;
        this.flushing = undefined;
        this.fallbackTimer = undefined;
        this.fallbackAttempt = 0;
    }

    scheduleFlush(instances) {
        if (this.closed) return;
        this.pending = instances.map(({id, type, x, z, level, ownerMapId, worldViewId}) =>
            ({id, type, x, z, level, ownerMapId, worldViewId}));
        clearTimeout(this.fallbackTimer);
        this.fallbackAttempt = 0;
        return this.startFlush();
    }

    startFlush() {
        this.flushing ??= Promise.resolve().then(() => this.drainFlushQueue());
        return this.flushing;
    }

    async drainFlushQueue() {
        try {
            while (this.pending) {
                const instances = this.pending;
                this.pending = undefined;
                try {
                    await this.workerPool.setNpcInstances(instances);
                } catch (error) {
                    if (this.closed) return;
                    if (this.pending) continue;
                    this.pending = instances;
                    if (this.fallbackAttempt < 8) {
                        const delay = Math.min(2000, 50 * 2 ** this.fallbackAttempt++);
                        this.fallbackTimer = setTimeout(() => this.startFlush(), delay);
                    } else {
                        console.warn("Could not update worker NPC instances", error);
                    }
                    break;
                }
            }
        } finally {
            this.flushing = undefined;
        }
    }

    clearLocal() {
        this.closed = true;
        clearTimeout(this.fallbackTimer);
        this.pending = undefined;
    }
}
