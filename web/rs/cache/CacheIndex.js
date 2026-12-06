import { Archive } from "./Archive.js";

export class GroupCache {
    constructor(load, capacity) {
        this.fetch = load;
        this.capacity = capacity;
        this.entries = new Map();
        this.pending = new Map();
    }

    async get(id) {
        if (this.entries.has(id)) {
            const value = this.entries.get(id);
            this.entries.delete(id);
            this.entries.set(id, value);
            return value;
        }
        if (this.pending.has(id)) return this.pending.get(id);
        const request = this.fetch(id).then(value => {
            this.entries.set(id, value);
            if (this.entries.size > this.capacity) this.entries.delete(this.entries.keys().next().value);
            return value;
        }).finally(() => this.pending.delete(id));
        this.pending.set(id, request);
        return request;
    }
}

export class CacheIndex {
    static async fetchGroup(index, id) {
        const response = await fetch(`/scene/cache/2777/${index}/${id}.bin`);
        if (!response.ok) throw new Error(`Cache group ${index}/${id}: ${response.status}`);
        return new Uint8Array(await response.arrayBuffer());
    }

    constructor(index, fileIds, preloaded) {
        this.groups = new GroupCache(async id => {
            if (!fileIds[id]) return;
            const bytes = preloaded?.[id] ?? await CacheIndex.fetchGroup(index, id);
            return Archive.decode(fileIds[id], bytes);
        }, 128);
    }
    getArchive(id) { return this.groups.get(id); }
}
