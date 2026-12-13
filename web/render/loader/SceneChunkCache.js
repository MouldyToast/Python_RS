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

    // IndexedDB clones the upload and its subarray views together. The expanded
    // WebGL layout is opaque, alpha, far opaque, far alpha (terrain is separate).
    geometryView(squareId, vertices, opaqueEnd) {
        const chunks = this.chunksOf(squareId);
        if (!chunks?.size) return;
        let opaque = 0, alpha = opaqueEnd, far = opaqueEnd;
        for (const {fragment} of chunks.values()) far += fragment.alpha.length;
        let farAlpha = far;
        for (const {fragment} of chunks.values()) {
            for (const range of fragment.sceneryRanges) farAlpha += range.farVertices?.length ?? 0;
        }
        const ranges = (items, translucent) => items.map(range => {
            if (!range.farVertices) return range;
            const start = translucent ? farAlpha : far;
            const end = start + range.farVertices.length;
            if (translucent) farAlpha = end;
            else far = end;
            return {...range, farVertices: vertices.subarray(start, end)};
        });
        const result = new Map();
        for (const [key, {signature, fragment}] of chunks) {
            const nextOpaque = opaque + fragment.opaque.length;
            const nextAlpha = alpha + fragment.alpha.length;
            result.set(key, {signature, fragment: {...fragment,
                opaque: vertices.subarray(opaque, nextOpaque),
                alpha: vertices.subarray(alpha, nextAlpha),
                sceneryRanges: ranges(fragment.sceneryRanges, false),
                translucentLocations: ranges(fragment.translucentLocations, true),
            }});
            opaque = nextOpaque;
            alpha = nextAlpha;
        }
        // Exclude layouts with extra, non-chunk geometry.
        if (opaque === opaqueEnd && farAlpha === vertices.length) return result;
    }

    store(squareId, chunks) {
        this.bytes -= this.squares.get(squareId)?.size ?? 0;
        this.squares.delete(squareId);
        let size = 0;
        const buffers = new Set();
        for (const {signature, fragment} of chunks.values()) {
            size += signature.length * 2;
            if (fragment.opaque && fragment.opaque.buffer === fragment.alpha.buffer) {
                buffers.add(fragment.opaque.buffer);
                for (const ranges of [fragment.sceneryRanges, fragment.translucentLocations]) {
                    for (const range of ranges) {
                        if (range.restY) buffers.add(range.restY.buffer);
                    }
                }
            } else size += fragment.byteLength;
        }
        for (const buffer of buffers) size += buffer.byteLength;
        if (size > this.maxBytes) return;
        this.squares.set(squareId, {chunks, size});
        this.bytes += size;
        for (const [id, square] of this.squares) {
            if (this.squares.size <= this.maxSquares && this.bytes <= this.maxBytes) break;
            this.bytes -= square.size;
            this.squares.delete(id);
        }
    }

    clear() {
        this.squares.clear();
        this.bytes = 0;
    }
}
