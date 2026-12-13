import { MemoryStore } from "./store/MemoryStore.js";
import { SparseMemoryStore } from "./store/SparseMemoryStore.js";

export class CacheSystem {
    static fromFiles(cacheFiles, presence, dat2) {
        const store = presence && dat2
            ? SparseMemoryStore.fromSparseFiles(cacheFiles, presence, dat2)
            : MemoryStore.fromFiles(cacheFiles);
        return new CacheSystem(store);
    }

    constructor(store) {
        this.store = store;
    }

    getStore() {
        return this.store;
    }
}
