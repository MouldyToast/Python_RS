import { MapElementType } from "./MapElementType.js";

export class ArchiveMapElementTypeLoader {
    constructor(configIndex) {
        this.index = configIndex;
        this.decoded = new Map();
    }

    async init() {
        this.files ??= await this.index.getArchive(35);
    }

    load(id) {
        if (!this.files?.has(id)) return;
        if (!this.decoded.has(id)) this.decoded.set(id, new MapElementType(this.files.get(id)));
        return this.decoded.get(id);
    }
}
