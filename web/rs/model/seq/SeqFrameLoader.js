import { GroupCache } from "../../cache/CacheIndex.js";
import { Dat2SeqFrame } from "./SeqFrame.js";

// Keep the synchronous draw interface while a sparse cache group is pending.
export function createPlayerSequenceLoaders(signal, scheduleDraw, archiveSeqTypeLoader, native) {
    function assetLoader(source, capacity) {
        const entries = new Map();
        return {
            load(id) {
                if (signal.aborted || !source) return;
                const resident = source.getLoaded(id);
                if (resident !== undefined) return resident;
                const previous = entries.get(id);
                if (previous && !(previous.retryAt <= performance.now())) {
                    if (!previous.pending) {
                        entries.delete(id);
                        entries.set(id, previous);
                    }
                    return previous.value;
                }
                const entry = { pending: true };
                entries.set(id, entry);
                void (async () => {
                    try {
                        entry.value = await source.load(id);
                    } catch {
                        entry.retryAt = performance.now() + 3000;
                    } finally {
                        entry.pending = false;
                        for (const [key, candidate] of entries) {
                            if (entries.size <= capacity) break;
                            if (!candidate.pending && candidate !== entry) entries.delete(key);
                        }
                        if (!signal.aborted) scheduleDraw();
                    }
                })();
            },
        };
    }
    return {
        seqTypeLoader: archiveSeqTypeLoader,
        seqFrameLoader: assetLoader(native?.seqFrameLoader, 512),
        skeletalSeqLoader: assetLoader(native?.skeletalSeqLoader, 48),
    };
}

export class Dat2SeqFrameLoader {
    constructor(index, baseLoader) {
        this.frameMaps = new GroupCache(async group => {
            const files = await index.getArchive(group);
            if (!files) return;
            const frames = new Map();
            await Promise.all(Array.from(files, async ([id, file]) => {
                frames.set(id, await Dat2SeqFrame.load(baseLoader, file));
            }));
            return frames;
        }, 128);
    }
    getLoaded(id) { return this.frameMaps.entries.get(id >>> 16)?.get(id & 65535); }
    async load(id) { return (await this.frameMaps.get(id >>> 16))?.get(id & 65535); }
}
