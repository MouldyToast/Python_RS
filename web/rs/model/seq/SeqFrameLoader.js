import { SkeletalSeq } from "../skeletal/SkeletalSeq.js";

// Transport adapter for TSPS SeqTypeLoader and Dat2SeqFrameLoader. The server
// decodes rev 243 archive records; cached frames are shared across all models.
export function createPlayerSequenceLoaders(signal, scheduleDraw, archiveSeqTypeLoader) {
    function assetLoader(directory, capacity, decode = value => value) {
        const entries = new Map();
        return {
            load(id) {
                if (signal.aborted) return;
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
