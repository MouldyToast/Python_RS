/** Last packed scenery fragments for each square in this render worker. */
export class SceneChunkCache {
    constructor(maxSquares = 4, maxBytes = 128 << 20) {
        this.maxSquares = Math.max(1, maxSquares | 0);
        this.maxBytes = Math.max(0, maxBytes | 0);
        this.squares = new Map();
        this.bytes = 0;
    }

    chunksOf(squareId) {
        return this.squares.get(squareId)?.chunks;
    }

    store(squareId, chunks) {
        this.bytes -= this.squares.get(squareId)?.size ?? 0;
        this.squares.delete(squareId);
        let size = 0;
        for (const {signature, fragment} of chunks.values()) {
            size += fragment.byteLength + signature.length * 2;
        }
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
