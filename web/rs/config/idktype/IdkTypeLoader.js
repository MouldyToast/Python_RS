import { IdkType } from "./IdkType.js";

export class ArchiveIdkTypeLoader {
    constructor(index) {
        this.index = index;
        this.types = new Map();
    }

    async ids() {
        return (await this.index.getArchive(3)).keys();
    }

    async load(id) {
        if (!this.types.has(id)) {
            const archive = await this.index.getArchive(3);
            if (!archive.has(id)) return;
            this.types.set(id, new IdkType(archive.get(id)));
        }
        return this.types.get(id);
    }
}
