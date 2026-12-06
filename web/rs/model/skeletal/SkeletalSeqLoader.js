import { GroupCache } from "../../cache/CacheIndex.js";
import { SkeletalSeq } from "./SkeletalSeq.js";

export class IndexSkeletalSeqLoader {
    constructor(index, baseLoader) {
        this.seqs = new GroupCache(async id => {
            const file = (await index.getArchive(id >>> 16))?.get(id & 65535);
            if (!file) return;
            return SkeletalSeq.load(baseLoader, file);
        }, 48);
    }
    getLoaded(id) { return this.seqs.entries.get(id); }
    load(id) { return this.seqs.get(id); }
}
