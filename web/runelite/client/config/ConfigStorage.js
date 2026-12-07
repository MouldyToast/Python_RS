// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
class MemoryConfigStorage {
    values = new Map();
    getItem(key) {
        return this.values.has(key) ? this.values.get(key) : null;
    }
    setItem(key, value) {
        this.values.set(key, value);
    }
    removeItem(key) {
        this.values.delete(key);
    }
    key(index) {
        return [
            ...this.values.keys()
        ][index] ?? null;
    }
    get length() {
        return this.values.size;
    }
}
export function defaultConfigStorage() {
    try {
        if (typeof window !== "undefined" && window.localStorage) {
            return window.localStorage;
        }
    } catch  {}
    return new MemoryConfigStorage();
}
