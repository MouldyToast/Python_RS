// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
export class ArchiveTypeLoader {
    constructor(Type, archive) {
        this.Type = Type;
        this.archive = archive;
        this.types = new Map();
    }

    load(id) {
        const data = this.archive?.get(id);
        if (!data) return;
        if (!this.types.has(id)) {
            const type = new this.Type(id);
            type.decode(data);
            this.types.set(id, type);
        }
        return this.types.get(id);
    }
}
