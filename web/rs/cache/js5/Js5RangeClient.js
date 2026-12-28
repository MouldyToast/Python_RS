// Adapted from RSPSApp/tsps (BSD-2-Clause). See web/runelite/LICENSE-TSPS.
import { Sector } from "../store/Sector.js";
import { validatePartialContentResponse } from "./HttpRange.js";
function groupKey(span) {
    return span.indexId + ":" + span.archiveId;
}
export class Js5RangeClient {
    dat2Url;
    store;
    maxConcurrent;
    static MERGE_GAP_BYTES = 256 * Sector.SIZE;
    static MAX_BATCH_BYTES = 2 * 1024 * 1024;
    static BLOCK_SECTORS = 512;
    static BATCH_DELAY_MS = 10;
    pending = new Map();
    fetchedListeners = [];
    activeFetches = 0;
    downloadedBytes = 0;
    getProgress() {
        return {
            pending: this.pending.size,
            active: this.activeFetches,
            downloadedBytes: this.downloadedBytes
        };
    }
    inFlightRanges = [];
    scheduled = false;
    rangeUnsupported = false;
    onRangeUnsupported;
    readStored;
    constructor(dat2Url, store, dat2Version, maxConcurrent = 6) {
        this.dat2Url = dat2Url;
        this.store = store;
        this.dat2Version = dat2Version;
        this.maxConcurrent = maxConcurrent;
        store.onMiss = (span) => {
            this.requestSpan(span, true);
        };
    }
    onFetched(listener) {
        this.fetchedListeners.push(listener);
    }
    requestGroup(indexId, archiveId, urgent = true) {
        if (this.store.isGroupPresent(indexId, archiveId)) {
            return Promise.resolve();
        }
        const span = this.store.getGroupSpan(indexId, archiveId);
        if (!span) {
            return Promise.resolve();
        }
        return this.requestSpan(span, urgent);
    }
    async settled(timeoutMs = 30000) {
        const deadline = performance.now() + timeoutMs;
        while (this.pending.size > 0 && !this.rangeUnsupported) {
            const remaining = deadline - performance.now();
            if (remaining <= 0) {
                console.warn(`[js5] Timed out waiting for ${this.pending.size} group fetches`);
                return;
            }
            const inFlight = Array.from(this.pending.values(), (group) => group.promise);
            await Promise.race([
                Promise.allSettled(inFlight),
                new Promise((resolve) => setTimeout(resolve, Math.min(remaining, 1000)))
            ]);
        }
    }
    requestSpan(span, urgent) {
        if (this.rangeUnsupported) {
            const rejected = Promise.reject(new Error("js5 disabled: server does not support Range requests"));
            rejected.catch(() => {});
            return rejected;
        }
        const key = groupKey(span);
        const existing = this.pending.get(key);
        if (existing) {
            if (urgent) {
                existing.urgent = true;
            }
            return existing.promise;
        }
        let resolve;
        let reject;
        const promise = new Promise((res, rej) => {
            resolve = res;
            reject = rej;
        });
        promise.catch(() => {});
        this.pending.set(key, {
            span,
            urgent,
            inFlight: false,
            resolve,
            reject,
            promise
        });
        this.schedule();
        return promise;
    }
    schedule() {
        if (this.scheduled || this.rangeUnsupported) {
            return;
        }
        this.scheduled = true;
        setTimeout(() => {
            this.scheduled = false;
            this.tick();
        }, Js5RangeClient.BATCH_DELAY_MS);
    }
    tick() {
        while (this.activeFetches < this.maxConcurrent) {
            const batch = this.takeNextBatch();
            if (!batch) {
                break;
            }
            this.fetchBatch(batch);
        }
    }
    takeNextBatch() {
        const waiting = [];
        for (const group of this.pending.values()) {
            if (!group.inFlight) {
                if (this.store.isGroupPresent(group.span.indexId, group.span.archiveId)) {
                    this.finishGroup(group);
                    continue;
                }
                waiting.push(group);
            }
        }
        if (waiting.length === 0) {
            return undefined;
        }
        waiting.sort((a, b) => a.span.startByte - b.span.startByte);
        const seedIndices = [
            ...waiting.map((group, index) => group.urgent ? index : -1).filter((index) => index >= 0),
            ...waiting.map((group, index) => group.urgent ? -1 : index).filter((index) => index >= 0)
        ];
        for (const seedIndex of seedIndices) {
            const groups = [
                waiting[seedIndex]
            ];
            let start = waiting[seedIndex].span.startByte;
            let end = start + waiting[seedIndex].span.byteLength;
            for (let i = seedIndex + 1; i < waiting.length; i++) {
                const span = waiting[i].span;
                if (span.startByte - end > Js5RangeClient.MERGE_GAP_BYTES) break;
                const nextEnd = Math.max(end, span.startByte + span.byteLength);
                if (nextEnd - start > Js5RangeClient.MAX_BATCH_BYTES) break;
                end = nextEnd;
                groups.push(waiting[i]);
            }
            for (let i = seedIndex - 1; i >= 0; i--) {
                const span = waiting[i].span;
                if (start - (span.startByte + span.byteLength) > Js5RangeClient.MERGE_GAP_BYTES) break;
                if (end - span.startByte > Js5RangeClient.MAX_BATCH_BYTES) break;
                start = Math.min(start, span.startByte);
                groups.push(waiting[i]);
            }
            const range = this.expandToBlock(start, end);
            if (this.inFlightRanges.some((active) => range.start < active.end && active.start < range.end)) {
                continue;
            }
            for (const group of groups)group.inFlight = true;
            this.inFlightRanges.push(range);
            return {
                groups,
                ...range
            };
        }
        return undefined;
    }
    expandToBlock(start, end) {
        const blockBytes = Js5RangeClient.BLOCK_SECTORS * Sector.SIZE;
        return {
            start: Math.floor(start / blockBytes) * blockBytes,
            end: Math.min(Math.ceil(end / blockBytes) * blockBytes, this.store.dat2.byteLength)
        };
    }
    async fetchBatch(batch) {
        this.activeFetches++;
        const startedAt = performance.now();
        const params = new URLSearchParams(globalThis.location?.search);
        const profile = params.get("map-profile") === "1";
        try {
            const bytes = await this.fetchRange(batch.start, batch.end - batch.start);
            this.downloadedBytes += bytes.byteLength;
            globalThis.sceneProbe?.range(batch, startedAt, bytes.byteLength, this);
            this.store.applyRange(batch.start, bytes);
            this.notifyFetched(batch.start, bytes);
            if (profile) console.info(`[js5-profile] range groups=${batch.groups.length} bytes=${bytes.byteLength} elapsed=${Math.round(performance.now() - startedAt)}ms pending=${this.pending.size} active=${this.activeFetches}`);
            for (const group of batch.groups) {
                this.finishGroup(group);
            }
        } catch (e) {
            globalThis.sceneProbe?.range(batch, startedAt, 0, this);
            for (const group of batch.groups) {
                this.pending.delete(groupKey(group.span));
                group.reject(e);
            }
            if (!this.rangeUnsupported) {
                console.warn("[js5] Range fetch failed:", e);
            }
        } finally{
            this.activeFetches--;
            const rangeIndex = this.inFlightRanges.findIndex((range) => range.start === batch.start && range.end === batch.end);
            if (rangeIndex >= 0) this.inFlightRanges.splice(rangeIndex, 1);
            for (const group of this.pending.values()) {
                if (!group.inFlight) {
                    this.schedule();
                    break;
                }
            }
        }
    }
    finishGroup(group) {
        const key = groupKey(group.span);
        if (!this.isChainContiguous(group.span)) {
            group.inFlight = true;
            console.warn(`[js5] Fragmented group ${key}, falling back to chain-following fetch`);
            this.fetchGroupByChain(group);
            return;
        }
        if (!this.store.isGroupPresent(group.span.indexId, group.span.archiveId)) {
            this.pending.delete(key);
            group.reject(new Error(`js5 fetch did not cover group ${key}`));
            return;
        }
        this.pending.delete(key);
        group.resolve();
    }
    isChainContiguous(span) {
        const nextSectorOffset = span.archiveId > 0xffff ? 6 : 4;
        let sector = span.startSector;
        for (let i = 0; i < span.sectorCount - 1; i++) {
            const base = sector * Sector.SIZE + nextSectorOffset;
            if (base + 3 > this.store.dat2.byteLength) {
                return false;
            }
            const u8 = this.store.dat2.read(base, 3);
            const next = u8[0] << 16 | u8[1] << 8 | u8[2];
            if (next !== sector + 1) {
                return false;
            }
            sector++;
        }
        return true;
    }
    async fetchGroupByChain(group) {
        const { span } = group;
        const key = groupKey(span);
        const extended = span.archiveId > 0xffff;
        const headerSize = extended ? Sector.EXTENDED_HEADER_SIZE : Sector.HEADER_SIZE;
        const dataPerSector = extended ? Sector.EXTENDED_DATA_SIZE : Sector.DATA_SIZE;
        const nextSectorOffset = extended ? 6 : 4;
        try {
            const data = new Int8Array(span.dataSize);
            let sector = span.startSector;
            let offset = 0;
            while (offset < span.dataSize) {
                if (sector <= 0) {
                    throw new Error(`Broken sector chain for group ${key}`);
                }
                const take = Math.min(dataPerSector, span.dataSize - offset);
                const bytes = await this.fetchRange(sector * Sector.SIZE, headerSize + take);
                if (bytes.byteLength < headerSize + take) {
                    throw new Error(`Short sector read for group ${key}`);
                }
                data.set(new Int8Array(bytes.buffer, bytes.byteOffset + headerSize, take), offset);
                offset += take;
                sector = bytes[nextSectorOffset] << 16 | bytes[nextSectorOffset + 1] << 8 | bytes[nextSectorOffset + 2];
            }
            this.store.setOverride(span.indexId, span.archiveId, data);
            this.pending.delete(key);
            group.resolve();
        } catch (e) {
            this.pending.delete(key);
            group.reject(e);
        }
    }
    async fetchRange(start, length) {
        const end = Math.min(start + length, this.store.dat2.byteLength);
        const stored = await this.readStored?.(start, end - start);
        globalThis.sceneProbe?.count(stored ? "range.stored" : "range.network");
        if (stored) return stored;
        const resp = await fetch(this.dat2Url, {
            headers: {
                Range: `bytes=${start}-${end - 1}`
            }
        });
        if (resp.status === 200) {
            try {
                resp.body?.cancel();
            } catch {}
            throw this.disableRangeRequests("Server does not support Range requests");
        }
        if (resp.status !== 206) {
            throw new Error(`Failed range fetch ${this.dat2Url} (${start}-${end}): ${resp.status}`);
        }
        try {
            validatePartialContentResponse(resp, start, end, this.dat2Url, this.store.dat2.byteLength, this.dat2Version);
        } catch (error) {
            try {
                resp.body?.cancel();
            } catch {}
            const message = error instanceof Error ? error.message : String(error);
            throw this.disableRangeRequests(message);
        }
        const bytes = new Uint8Array(await resp.arrayBuffer());
        if (bytes.byteLength !== end - start) {
            throw new Error(`Truncated range fetch ${this.dat2Url} (${start}-${end}): ` + `received ${bytes.byteLength} of ${end - start} bytes`);
        }
        return bytes;
    }
    disableRangeRequests(reason) {
        const error = new Error(`js5 disabled: ${reason}`);
        if (this.rangeUnsupported) {
            return error;
        }
        this.rangeUnsupported = true;
        for (const [key, group] of this.pending) {
            if (!group.inFlight) {
                this.pending.delete(key);
                group.reject(error);
            }
        }
        this.onRangeUnsupported?.();
        return error;
    }
    notifyFetched(byteOffset, bytes) {
        for (const listener of this.fetchedListeners) {
            try {
                listener(byteOffset, bytes);
            } catch (e) {
                console.warn("[js5] Fetch listener failed:", e);
            }
        }
    }
}
