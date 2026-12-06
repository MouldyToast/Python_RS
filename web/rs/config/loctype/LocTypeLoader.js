import { LocType } from "./LocType.js";

// Cache 2777 location definitions are decoded from config archive 6 by the cache server.
export class ArchiveLocTypeLoader {
    async init(signal) {
        if (this.types) return;
        const response = await fetch("/scene/loc/instance-types.json", { signal });
        if (!response.ok) throw new Error(`Location definitions: HTTP ${response.status}`);
        this.types = await response.json();
    }

    load(id) {
        return new LocType(id, this.types[id]);
    }
}
