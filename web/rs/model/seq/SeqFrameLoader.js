import { CacheIndex, GroupCache } from "../../cache/CacheIndex.js";
import { Dat2SeqFrame } from "./SeqFrame.js";
import { IndexSeqBaseLoader } from "./SeqBaseLoader.js";
import { IndexSkeletalSeqLoader } from "../skeletal/SkeletalSeqLoader.js";
import { SkeletalSeq } from "../skeletal/SkeletalSeq.js";

// Keep the synchronous draw interface while a sparse cache group is pending.
export function createPlayerSequenceLoaders(signal, scheduleDraw, archiveSeqTypeLoader, native) {
    function assetLoader(directory, capacity, decode = value => value, source) {
        const entries = new Map();
        return {
            load(id) {
                if (signal.aborted) return;
                const resident = source?.getLoaded(id);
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
                        if (source) {
                            entry.value = await source.load(id);
                            return;
                        }
                        const response = await fetch(`/scene/player/${directory}/${id}.json`, { signal });
                        if (response.status === 404) return;
                        if (!response.ok) throw new Error(response.statusText);
                        entry.value = decode(await response.json());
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
    const seqTypeLoader = archiveSeqTypeLoader ?? assetLoader("seq", 256);
    if (native) return {
        seqTypeLoader,
        seqFrameLoader: assetLoader(null, 512, undefined, native.seqFrameLoader),
        skeletalSeqLoader: assetLoader(null, 48, undefined, native.skeletalSeqLoader),
    };
    const frameMaps = assetLoader("frames", 128);
    const seqFrameLoader = {
        load(frameId) {
            const archive = frameMaps.load(frameId >>> 16);
            return decodeSeqFrame(archive, frameId);
        },
    };
    const skeletalSeqLoader = assetLoader("skeletal", 48, record => new SkeletalSeq(record));
    return { seqTypeLoader, seqFrameLoader, skeletalSeqLoader };
}

export function decodeSeqFrame(archive, frameId) {
    const frame = archive?.frames[frameId & 0xffff];
    if (!frame) return;
    const [baseId, transforms] = frame;
    const [types, labels] = archive.bases[baseId];
    return { baseId, types, labels, transforms };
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

export function createCacheAnimationLoaders(indices) {
    const base = new IndexSeqBaseLoader(new CacheIndex(1, indices[1]));
    return {
        seqFrameLoader: new Dat2SeqFrameLoader(new CacheIndex(0, indices[0]), base),
        skeletalSeqLoader: new IndexSkeletalSeqLoader(new CacheIndex(22, indices[22]), base),
    };
}
