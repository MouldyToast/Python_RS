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

    store(squareId, chunks) {
        this.bytes -= this.squares.get(squareId)?.size ?? 0;
        this.squares.delete(squareId);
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
        this.squares.set(squareId, {chunks, size});
        this.bytes += size;
        for (const [id, square] of this.squares) {
            if (this.squares.size <= this.maxSquares && this.bytes <= this.maxBytes) break;
            globalThis.sceneProbe?.count(this.squares.size > this.maxSquares ? "chunk.evictCount" : "chunk.evictBytes");
            this.bytes -= square.size;
            this.squares.delete(id);
        }
        globalThis.sceneProbe?.peak("chunk.retainedBytes", this.bytes);
    }

    clear() {
        this.squares.clear();
        this.bytes = 0;
    }
}
