// Cache 2777 location sizes are decoded from config archive 6 by the cache server.
export class ArchiveLocTypeLoader {
    async init(signal) {
        if (this.sizes) return;
        const response = await fetch("/scene/loc/sizes.json", { signal });
        if (!response.ok) throw new Error(`Location sizes: HTTP ${response.status}`);
        this.sizes = await response.json();
    }

    load(id) {
        const [sizeX, sizeY] = this.sizes[id] ?? [1, 1];
        return { sizeX, sizeY };
    }
}
