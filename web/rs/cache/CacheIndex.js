import gameCache from "../../game-cache.json" with { type: "json" };
import { Archive } from "./Archive.js";
import { Container } from "./Container.js";
import { ByteBuffer } from "../io/ByteBuffer.js";
import { isGroupMissingError } from "./js5/GroupMissingError.js";

export class GroupCache {
    constructor(load, capacity) {
        this.fetch = load;
        this.capacity = capacity;
        this.entries = new Map();
        this.pending = new Map();
    }

    async get(id) {
        globalThis.sceneProbe?.group(this, id);
        if (this.entries.has(id)) {
            const value = this.entries.get(id);
            this.entries.delete(id);
            this.entries.set(id, value);
            return value;
        }
        if (this.pending.has(id)) return this.pending.get(id);
        const request = this.fetch(id).then(value => {
            this.entries.set(id, value);
            if (this.probeLayer && this.entries.size > this.capacity) globalThis.sceneProbe?.count(this.probeLayer + ".evict");
            if (this.entries.size > this.capacity) this.entries.delete(this.entries.keys().next().value);
            return value;
        }).finally(() => this.pending.delete(id));
        this.pending.set(id, request);
        return request;
    }
}

export class CacheIndex {
    static META_INDEX_ID = 255;

    static async fetchGroup(index, id, origin = "", request = fetch) {
        const endFetch = globalThis.sceneProbe?.span("httpGroup");
        const response = await request(`${origin}/scene/cache/${gameCache.cache}/${index}/${id}.dat2`);
        if (!response.ok) throw new Error(`Cache group ${index}/${id}: ${response.status}`);
        const buffer = new ByteBuffer(new Uint8Array(await response.arrayBuffer()));
        endFetch?.();
        const end = globalThis.sceneProbe?.span("decompress");
        const container = await Container.decode(buffer);
        end?.();
        return container.data;
    }

    static async read(index, id, store, js5) {
        try {
            let bytes;
            try {
                bytes = store.read(index, id);
            } catch (error) {
                if (!js5 || !isGroupMissingError(error)) throw error;
                const endWait = globalThis.sceneProbe?.span("sparseWait");
                await js5.requestGroup(index, id);
                endWait?.();
                bytes = store.read(index, id);
            }
            const end = globalThis.sceneProbe?.span("decompress");
            const container = await Container.decode(new ByteBuffer(bytes));
            end?.();
            return container.data;
        } catch {
            globalThis.sceneProbe?.count("httpFallback");
            return CacheIndex.fetchGroup(index, id);
        }
    }

    constructor(index, fileIds, preloaded, names, fetchGroup = CacheIndex.fetchGroup) {
        this.names = names;
        this.fileIds = fileIds;
        this.groups = new GroupCache(async id => {
            if (!fileIds[id]) return;
            const bytes = preloaded?.[id] ?? await fetchGroup(index, id);
            const end = globalThis.sceneProbe?.span("archiveSplit");
            const archive = Archive.decode(fileIds[id], bytes);
            end?.();
            return archive;
        }, 128);
        if (globalThis.sceneProbe) this.groups.probeLayer = index === 5 ? "mapArchive" : "archive";
    }
    getArchiveId(name) {
        let hash = 0;
        for (const character of name.toLowerCase()) hash = (Math.imul(hash, 31) + character.charCodeAt(0)) | 0;
        return this.names?.[hash] ?? -1;
    }

    getArchive(id) { return this.groups.get(id); }

    getArchiveCount() { return this.archiveCount ??= Object.keys(this.fileIds).length; }

    async getFile(group, file) {
        return (await this.getArchive(group))?.get(file);
    }

    getFileSmart(id) {
        return this.getArchiveCount() === 1 ? this.getFile(0, id) : this.getFile(id, 0);
    }
}
