import { GroupCache } from "../cache/CacheIndex.js";
import { ByteBuffer } from "../io/ByteBuffer.js";
import { SoundEffect } from "./legacy/SoundEffect.js";

export class SoundEffectLoader {
    constructor(index) {
        this.effects = new GroupCache(async id => {
            const data = (await index.getArchive(id))?.get(0);
            if (!data) return;
            const effect = SoundEffect.decode(new ByteBuffer(data));
            const delayCycles = effect.calculateDelay();
            const raw = effect.toRawSound();
            if (raw.samples.length) return { ...raw, delayCycles };
        }, 64);
    }

    load(id) { return this.effects.get(id); }
}
