// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { SoundEffect } from "../../../../rs/audio/legacy/SoundEffect.js";
import { ByteBuffer } from "../../../../rs/io/ByteBuffer.js";
import { loadVorbisSample } from "../../VorbisWasm.js";

export class SoundCache {
    constructor(cache) {
        this.cache = cache;
    }

    async method883(id) {
        const index = this.cache.samples;
        if (!index) return null;
        const singleArchive = index.getArchiveCount() === 1;
        return loadVorbisSample(index, singleArchive ? 0 : id, singleArchive ? id : 0);
    }

    async method881(id) {
        const bytes = await this.cache.effects?.getFileSmart(id);
        if (!bytes) return null;
        return {...SoundEffect.decode(new ByteBuffer(bytes)).toRawSound(), looped: false};
    }
}
