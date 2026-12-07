// Pinned TSPS VertexBuffer SD layout. Positions use cache units and Y points down.
const position = value => Math.max(0, Math.min(32768, value + 16384)) | 0;
const packFloat11 = value => Math.max(0, Math.min(2047, 1024 - Math.round(value * 64)));

export class VertexBuffer {
    static STRIDE = 12;

    constructor(maxVertices) {
        this.words = new Uint32Array(maxVertices * 3);
        this.count = 0;
        let capacity = 1;
        while (capacity < maxVertices * 2) capacity *= 2;
        this.slots = new Uint32Array(capacity);
    }

    addVertex(x, y, z, hsl, alpha, u, v, textureId, priority = 0) {
        if (textureId >= 1024) textureId = -1;
        const textured = textureId !== -1;
        if (textured) hsl = (hsl & 127) | ((textureId & 511) << 7);
        const uPacked = packFloat11(u);
        const a = ((position(x) << 17) | ((uPacked & 63) << 11) | packFloat11(v)) >>> 0;
        const b = (position(-y) | (hsl << 15) | (Number(textured) << 31)) >>> 0;
        const c = ((position(z) << 17) | (alpha << 9) | ((priority & 7) << 6) | (((textureId >> 9) & 1) << 5) | (uPacked >> 6)) >>> 0;
        let hash = Math.imul(a, 0x85ebca6b) ^ Math.imul(b, 0xc2b2ae35);
        hash = Math.imul(hash ^ (hash >>> 16) ^ c, 0x85ebca6b);
        const mask = this.slots.length - 1;
        let slot = (hash ^ (hash >>> 16)) & mask;
        while (this.slots[slot]) {
            const index = this.slots[slot] - 1;
            const k = index * 3;
            if (this.words[k] === a && this.words[k + 1] === b && this.words[k + 2] === c) return index;
            slot = (slot + 1) & mask;
        }
        const index = this.count++;
        this.words[index * 3] = a;
        this.words[index * 3 + 1] = b;
        this.words[index * 3 + 2] = c;
        this.slots[slot] = index + 1;
        return index;
    }
}
// TSPS VertexBuffer.compressPriority maps the cache's twelve painter priorities to three GPU bits.
export function compressPriority(priority) {
    if (priority < 0) return 0;
    if (priority <= 3) return priority;
    if (priority <= 7) return 4 + ((priority - 4) >> 1);
    return 6 + ((priority - 8) >> 1);
}
