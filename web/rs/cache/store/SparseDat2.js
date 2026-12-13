// Adapted from RSPSApp/tsps (BSD-2-Clause). See web/runelite/LICENSE-TSPS.
import { Sector } from "./Sector.js";
export class SparseDat2 {
    byteLength;
    shared;
    chunks;
    static CHUNK_BYTES = Sector.SIZE * 2048;
    #listeners = new Set();
    constructor(byteLength, shared, chunks = []) {
        this.byteLength = byteLength;
        this.shared = shared;
        this.chunks = chunks;
    }
    static from(data) {
        return new SparseDat2(data.byteLength, data.shared, data.chunks);
    }
    onChunk(listener) {
        this.#listeners.add(listener);
        return () => this.#listeners.delete(listener);
    }
    addChunk(index, chunk) {
        this.chunks[index] ??= chunk;
    }
    get allocatedBytes() {
        return this.chunks.reduce((sum, chunk) => sum + (chunk?.byteLength ?? 0), 0);
    }
    hasRange(offset, length) {
        const last = Math.floor((Math.min(offset + length, this.byteLength) - 1) / SparseDat2.CHUNK_BYTES);
        for (let index = Math.floor(offset / SparseDat2.CHUNK_BYTES); index <= last; index++) {
            if (!this.chunks[index]) return false;
        }
        return true;
    }
    view(offset, length) {
        const index = Math.floor(offset / SparseDat2.CHUNK_BYTES);
        const chunk = this.chunks[index];
        const local = offset - index * SparseDat2.CHUNK_BYTES;
        if (!chunk || local + length > chunk.byteLength) return undefined;
        return new Int8Array(chunk, local, length);
    }
    write(offset, bytes) {
        let written = 0;
        while (written < bytes.byteLength && offset + written < this.byteLength) {
            const position = offset + written;
            const index = Math.floor(position / SparseDat2.CHUNK_BYTES);
            const chunk = this.chunk(index);
            const local = position - index * SparseDat2.CHUNK_BYTES;
            const take = Math.min(bytes.byteLength - written, chunk.byteLength - local);
            new Uint8Array(chunk).set(bytes.subarray(written, written + take), local);
            written += take;
        }
    }
    read(offset, length) {
        const out = new Uint8Array(Math.max(0, Math.min(length, this.byteLength - offset)));
        let copied = 0;
        while (copied < out.byteLength) {
            const position = offset + copied;
            const index = Math.floor(position / SparseDat2.CHUNK_BYTES);
            const local = position - index * SparseDat2.CHUNK_BYTES;
            const chunkLength = Math.min(SparseDat2.CHUNK_BYTES, this.byteLength - index * SparseDat2.CHUNK_BYTES);
            const take = Math.min(out.byteLength - copied, chunkLength - local);
            const chunk = this.chunks[index];
            if (chunk) out.set(new Uint8Array(chunk, local, take), copied);
            copied += take;
        }
        return out;
    }
    chunk(index) {
        const existing = this.chunks[index];
        if (existing) return existing;
        const size = Math.min(SparseDat2.CHUNK_BYTES, this.byteLength - index * SparseDat2.CHUNK_BYTES);
        const chunk = this.shared ? new SharedArrayBuffer(size) : new ArrayBuffer(size);
        this.chunks[index] = chunk;
        for (const listener of this.#listeners)listener(index, chunk);
        return chunk;
    }
}
