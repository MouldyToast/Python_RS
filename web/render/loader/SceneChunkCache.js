let defaultMaxSquares = 4;
let defaultMaxBytes = 128 << 20;

export function setSceneChunkCacheLimits(maxSquares, maxBytes) {
    defaultMaxSquares = Math.max(1, maxSquares | 0);
    defaultMaxBytes = Math.max(0, maxBytes | 0);
}

/** Last packed scenery fragments for each square in this render worker. */
export class SceneChunkCache {
    constructor(maxSquares = defaultMaxSquares, maxBytes = defaultMaxBytes) {
        this.maxSquares = Math.max(1, maxSquares | 0);
        this.maxBytes = Math.max(0, maxBytes | 0);
        this.squares = new Map();
        this.bytes = 0;
    }

    // Keep only bounded IDs for diagnostic attribution. No evicted data.
    noteLookup(squareId) {
        if (globalThis.sceneProbe && !this.squares.has(squareId))
            globalThis.sceneProbe.count(this.evicted?.has(squareId) ? "chunk.priorEviction" : "chunk.noPrior");
    }

    chunksOf(squareId) {
        return this.squares.get(squareId)?.chunks;
    }

    // IndexedDB clones the two packed uploads once, including these views.
    geometryView(squareId, vertices, indices) {
        const chunks = this.chunksOf(squareId);
        if (!chunks?.size || !vertices || !indices) return;
        const result = new Map();
        for (const [key, chunk] of chunks) {
            const {fragment, vertexOffset, indexOffset} = chunk;
            const start = vertexOffset * 3;
            if (start + fragment.vertices.length > vertices.length ||
                indexOffset + fragment.indices.length > indices.length) return;
            result.set(key, {...chunk, fragment: {...fragment,
                vertices: vertices.subarray(start, start + fragment.vertices.length),
                indices: indices.subarray(indexOffset, indexOffset + fragment.indices.length),
                indexBase: vertexOffset,
            }});
        }
        return result;
    }

    // Stored fragments alias the final upload. Reject malformed subviews
    // independently of the resident data, before they can be appended.
    restore(squareId, chunks, mesh) {
        if (!chunks?.size || !mesh) {
            globalThis.sceneProbe?.count("chunk.unavailable");
            return;
        }
        for (const [id, {fragment: f, vertexOffset, indexOffset, signature}] of chunks) {
            const view = (array, whole, offset) => array instanceof Uint32Array &&
                array.buffer === whole.buffer && array.byteOffset === whole.byteOffset + offset * 4 &&
                offset >= 0 && offset + array.length <= whole.length;
            if (!Number.isInteger(id) || typeof signature !== "string" ||
                !Number.isInteger(vertexOffset) || !Number.isInteger(indexOffset) ||
                !view(f.vertices, mesh.vertices, vertexOffset * 3) || f.vertices.length % 3 ||
                !view(f.indices, mesh.indices, indexOffset) || f.indexBase !== vertexOffset ||
                !Array.isArray(f.commands) || !Array.isArray(f.animatedLocations) ||
                ![f.opaque, f.alpha].every(group => Array.isArray(group?.full) &&
                    Array.isArray(group.lod) && Array.isArray(group.ungrouped))) {
                globalThis.sceneProbe?.count("chunk.incompatible");
                return;
            }
        }
        if (this.store(squareId, chunks)) globalThis.sceneProbe?.count("chunk.restored", chunks.size);
    }

    forget(squareId) {
        this.bytes -= this.squares.get(squareId)?.size ?? 0;
        this.squares.delete(squareId);
    }

    store(squareId, chunks) {
        this.forget(squareId);
        let size = 0;
        const buffers = new Set();
        for (const {signature, fragment} of chunks.values()) {
            size += signature.length * 2;
            if (fragment.vertices) {
                buffers.add(fragment.vertices.buffer);
                buffers.add(fragment.indices.buffer);
            } else size += fragment.byteLength;
        }
        for (const buffer of buffers) size += buffer.byteLength;
        if (size > this.maxBytes) globalThis.sceneProbe?.count("chunk.oversize");
        if (size > this.maxBytes) return;
        this.evicted?.delete(squareId);
        this.squares.set(squareId, {chunks, size});
        this.bytes += size;
        for (const [id, square] of this.squares) {
            if (this.squares.size <= this.maxSquares && this.bytes <= this.maxBytes) break;
            globalThis.sceneProbe?.count(this.squares.size > this.maxSquares ? "chunk.evictCount" : "chunk.evictBytes");
            if (globalThis.sceneProbe) {
                this.evicted ??= new Set();
                this.evicted.add(id);
                if (this.evicted.size > 128) this.evicted.delete(this.evicted.values().next().value);
                globalThis.sceneProbe.count("chunk.evictedBytes", square.size);
            }
            this.forget(id);
        }
        globalThis.sceneProbe?.peak("chunk.retainedBytes", this.bytes);
        return true;
    }

    clear() {
        this.squares.clear();
        this.evicted?.clear();
        this.bytes = 0;
    }
}
