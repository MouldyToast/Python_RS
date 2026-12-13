// Adapted from RSPSApp/tsps (BSD-2-Clause). See web/runelite/LICENSE-TSPS.
import { openCache } from "../CacheFiles.js";
import { Sector } from "../store/Sector.js";
const RANGE_SEGMENT = "/range/";
const RANGE_START_HEADER = "Range-Start";
const RANGE_KEY_HEADER = "Range-Key";
const FLUSH_DELAY_MS = 1500;
export class Js5Persistence {
    dat2Path;
    buffer;
    cachePromise;
    persistedSectors;
    pendingRuns = [];
    flushTimer;
    flushChain = Promise.resolve();
    storedRanges;
    static async hasFullDat2(cacheName, dat2Path) {
        try {
            const cache = await openCache(cacheName);
            return !!await cache.match(dat2Path);
        } catch  {
            return false;
        }
    }
    constructor(cacheName, dat2Path, buffer) {
        this.dat2Path = dat2Path;
        this.buffer = buffer;
        this.cachePromise = openCache(cacheName);
        const sectorCount = Math.ceil(buffer.byteLength / Sector.SIZE);
        this.persistedSectors = new Uint8Array(sectorCount + 7 >> 3);
    }
    async restore(apply) {
        const cache = await this.cachePromise;
        if (!cache.matchAll) {
            return 0;
        }
        let restored = 0;
        try {
            const responses = await cache.matchAll(this.dat2Path + RANGE_SEGMENT, {
                ignoreSearch: true
            });
            for (const resp of responses) {
                const startHeader = resp.headers.get(RANGE_START_HEADER);
                if (startHeader === null) {
                    continue;
                }
                const byteOffset = Number(startHeader);
                if (!Number.isInteger(byteOffset) || byteOffset < 0) {
                    continue;
                }
                const bytes = new Uint8Array(await resp.arrayBuffer());
                apply(byteOffset, bytes);
                this.markPersisted(byteOffset, bytes.byteLength);
                restored += bytes.byteLength;
            }
        } catch (e) {
            console.warn("[js5] Failed restoring persisted ranges:", e);
        }
        return restored;
    }
    async read(offset, length) {
        try {
            const parts = [];
            let cursor = offset;
            for (const range of (await this.stored())) {
                if (range.end <= cursor) continue;
                if (range.start > cursor) return undefined;
                const resp = await (await this.cachePromise).match(range.key);
                if (!resp) return undefined;
                const end = Math.min(offset + length, range.end);
                const part = (await resp.blob()).slice(cursor - range.start, end - range.start);
                if (part.size !== end - cursor) return undefined;
                parts.push(part);
                cursor = end;
                if (cursor === offset + length) {
                    return new Uint8Array(await (parts.length === 1 ? parts[0] : new Blob(parts)).arrayBuffer());
                }
            }
            return undefined;
        } catch  {
            return undefined;
        }
    }
    stored() {
        this.storedRanges ??= (async () => {
            const cache = await this.cachePromise;
            if (!cache.matchAll) return [];
            const ranges = [];
            try {
                for (const resp of (await cache.matchAll(this.dat2Path + RANGE_SEGMENT, {
                    ignoreSearch: true
                }))) {
                    const start = Number(resp.headers.get(RANGE_START_HEADER));
                    const length = Number(resp.headers.get("Content-Length"));
                    const key = resp.headers.get(RANGE_KEY_HEADER);
                    void resp.body?.cancel();
                    if (!key || !Number.isInteger(start) || start < 0 || !(length > 0)) continue;
                    ranges.push({
                        start,
                        end: start + length,
                        key
                    });
                    this.markPersisted(start, length);
                }
            } catch (e) {
                console.warn("[js5] Failed listing persisted ranges:", e);
            }
            return ranges.sort((a, b) => a.start - b.start || b.end - a.end);
        })();
        return this.storedRanges;
    }
    queue(byteOffset, byteLength) {
        const start = Math.floor(byteOffset / Sector.SIZE);
        const endByte = Math.min(byteOffset + byteLength, this.buffer.byteLength);
        const end = endByte >= this.buffer.byteLength ? Math.ceil(endByte / Sector.SIZE) : Math.floor(endByte / Sector.SIZE);
        if (end <= start || this.isRunPersisted(start, end)) {
            return;
        }
        this.pendingRuns.push({
            start,
            end
        });
        this.scheduleFlush();
    }
    scheduleFlush() {
        if (this.flushTimer === undefined) {
            this.flushTimer = setTimeout(() => {
                this.flushTimer = undefined;
                this.flush();
            }, FLUSH_DELAY_MS);
        }
    }
    flush() {
        const runs = this.mergePendingRuns();
        this.pendingRuns = [];
        if (runs.length === 0) {
            return this.flushChain;
        }
        this.flushChain = this.flushChain.then(async () => {
            const cache = await this.cachePromise;
            await this.stored();
            for (const run of runs) {
                try {
                    await this.persistRun(cache, run);
                } catch (e) {
                    console.warn("[js5] Failed persisting range:", e);
                }
            }
        }).catch((e) => {
            console.warn("[js5] Failed persisting ranges:", e);
        });
        return this.flushChain;
    }
    async persistRun(cache, run) {
        let { start, end } = run;
        while (start < end && this.isSectorPersisted(start)) {
            start++;
        }
        while (end > start && this.isSectorPersisted(end - 1)) {
            end--;
        }
        if (end <= start) {
            return;
        }
        const startByte = start * Sector.SIZE;
        const endByte = Math.min(end * Sector.SIZE, this.buffer.byteLength);
        const copy = this.buffer.read(startByte, endByte - startByte);
        const url = `${this.dat2Path}${RANGE_SEGMENT}?s=${start}&n=${end - start}`;
        const resp = new Response(copy, {
            status: 200,
            headers: {
                "Content-Type": "application/octet-stream",
                "Content-Length": copy.byteLength.toString(),
                [RANGE_START_HEADER]: startByte.toString(),
                [RANGE_KEY_HEADER]: url
            }
        });
        try {
            Object.defineProperty(resp, "url", {
                value: url
            });
        } catch {}
        await cache.put(url, resp);
        this.markPersisted(startByte, endByte - startByte);
    }
    mergePendingRuns() {
        if (this.pendingRuns.length === 0) {
            return [];
        }
        const sorted = [
            ...this.pendingRuns
        ].sort((a, b) => a.start - b.start);
        const merged = [
            sorted[0]
        ];
        for (let i = 1; i < sorted.length; i++) {
            const last = merged[merged.length - 1];
            if (sorted[i].start <= last.end) {
                last.end = Math.max(last.end, sorted[i].end);
            } else {
                merged.push({
                    ...sorted[i]
                });
            }
        }
        return merged;
    }
    markPersisted(byteOffset, byteLength) {
        const start = Math.floor(byteOffset / Sector.SIZE);
        const endByte = Math.min(byteOffset + byteLength, this.buffer.byteLength);
        const end = endByte >= this.buffer.byteLength ? Math.ceil(endByte / Sector.SIZE) : Math.floor(endByte / Sector.SIZE);
        for (let s = start; s < end; s++) {
            this.persistedSectors[s >> 3] |= 1 << (s & 7);
        }
    }
    isSectorPersisted(sector) {
        return (this.persistedSectors[sector >> 3] & 1 << (sector & 7)) !== 0;
    }
    isRunPersisted(start, end) {
        for (let s = start; s < end; s++) {
            if (!this.isSectorPersisted(s)) {
                return false;
            }
        }
        return true;
    }
}
