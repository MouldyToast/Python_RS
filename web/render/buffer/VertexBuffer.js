// Pinned TSPS VertexBuffer SD layout. Positions use cache units and Y points down.
const position = value => Math.max(0, Math.min(32768, value + 16384)) | 0;
const packFloat11 = value => Math.max(0, Math.min(2047, 1024 - Math.round(value * 64)));

function vertexHash(a, b, c) {
    let hash = Math.imul(a, 0x85ebca6b) ^ Math.imul(b, 0xc2b2ae35);
    hash = Math.imul(hash ^ (hash >>> 16) ^ c, 0x85ebca6b);
    return hash ^ (hash >>> 16);
}

export class VertexBuffer {
    static STRIDE = 12;

    static packedPriorityTables = new WeakMap();

    // Preserve distinct painter bands when the model uses at most eight priorities.
    static packedPriorities(priorities) {
        let table = this.packedPriorityTables.get(priorities);
        if (table) return table;
        const used = new Set(priorities);
        table = new Uint8Array(256);
        let previous = -1, remaining = used.size;
        for (let p = 0; p < 256; p++) {
            const band = compressPriority(p);
            if (used.size <= 8 && used.has(p)) {
                previous = Math.min(Math.max(previous + 1, band), 8 - remaining--);
                table[p] = previous;
            } else table[p] = band;
        }
        this.packedPriorityTables.set(priorities, table);
        return table;
    }

    constructor(maxVertices) {
        this.words = new Uint32Array(maxVertices * 3);
        this.count = 0;
        let capacity = 1;
        while (capacity < maxVertices * 2) capacity *= 2;
        this.slots = new Uint32Array(capacity);
    }

    ensureSize(count) {
        if (count * 3 <= this.words.length) return;
        const capacity = Math.max(count, this.words.length / 3 * 2);
        const words = new Uint32Array(capacity * 3);
        words.set(this.words);
        this.words = words;
        let slotCount = this.slots.length;
        while (slotCount < capacity * 2) slotCount *= 2;
        const slots = new Uint32Array(slotCount);
        const mask = slots.length - 1;
        for (let index = 0; index < this.count; index++) {
            const start = index * 3;
            let slot = vertexHash(words[start], words[start + 1], words[start + 2]) & mask;
            while (slots[slot]) slot = (slot + 1) & mask;
            slots[slot] = index + 1;
        }
        this.slots = slots;
    }

    addVertex(x, y, z, hsl, alpha, u, v, textureId, priority = 0) {
        if (textureId >= 1024) textureId = -1;
        const textured = textureId !== -1;
        if (textured) hsl = (hsl & 127) | ((textureId & 511) << 7);
        const uPacked = packFloat11(u);
        const a = ((position(x) << 17) | ((uPacked & 63) << 11) | packFloat11(v)) >>> 0;
        const b = (position(-y) | (hsl << 15) | (Number(textured) << 31)) >>> 0;
        const c = ((position(z) << 17) | (alpha << 9) | ((priority & 7) << 6) | (((textureId >> 9) & 1) << 5) | (uPacked >> 6)) >>> 0;
        const hash = vertexHash(a, b, c);
        let mask = this.slots.length - 1;
        let slot = hash & mask;
        while (this.slots[slot]) {
            const index = this.slots[slot] - 1;
            const k = index * 3;
            if (this.words[k] === a && this.words[k + 1] === b && this.words[k + 2] === c) return index;
            slot = (slot + 1) & mask;
        }
        if (this.count * 3 === this.words.length) {
            this.ensureSize(this.count + 1);
            mask = this.slots.length - 1;
            slot = hash & mask;
            while (this.slots[slot]) slot = (slot + 1) & mask;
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
