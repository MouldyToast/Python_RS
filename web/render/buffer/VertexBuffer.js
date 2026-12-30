import { Int32IndexMap } from "../../common/utils/Int32IndexMap.js";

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
        const used = new Uint8Array(256);
        for (let i = 0; i < priorities.length; i++) used[priorities[i] & 0xff] = 1;
        let distinct = 0;
        for (let p = 0; p < 256; p++) distinct += used[p];
        table = new Uint8Array(256);
        let previous = -1;
        let rank = 0;
        for (let p = 0; p < 256; p++) {
            const band = VertexBuffer.compressPriority(p);
            if (!used[p] || distinct > 8) {
                table[p] = band;
                continue;
            }
            previous = Math.min(Math.max(band, previous + 1), 7 - (distinct - 1 - rank));
            table[p] = previous;
            rank++;
        }
        VertexBuffer.packedPriorityTables.set(priorities, table);
        return table;
    }

    constructor(maxVertices) {
        this.words = new Uint32Array(maxVertices * 3);
        this.count = 0;
        this.vertexIndices = new Int32IndexMap();
    }

    ensureSize(count) {
        const required = this.count + count;
        if (required * 3 <= this.words.length) return false;
        const capacity = Math.max(128, required, this.words.length / 3 * 2);
        const words = new Uint32Array(capacity * 3);
        words.set(this.words);
        this.words = words;
        if (this.faceBias) {
            const grown = new Int8Array(capacity);
            grown.set(this.faceBias);
            this.faceBias = grown;
        }
        return true;
    }

    // Only scenery with biased faces needs this additional signed attribute.
    // Keep all three SD words intact, including textured UVs and transparency.
    append(words, faceBias) {
        const count = words.length / 3;
        this.ensureSize(count);
        this.words.set(words, this.count * 3);
        if (faceBias) {
            this.faceBias ??= new Int8Array(this.words.length / 3);
            this.faceBias.set(faceBias, this.count);
        } else {
            this.faceBias?.fill(0, this.count, this.count + count);
        }
        this.count += count;
    }

    addVertex(x, y, z, hsl, alpha, u, v, textureId, reuseVertex = true, priority = 0, priorityIsPacked = false, bias = 0) {
        if (textureId >= 1024) textureId = -1;
        const textured = textureId !== -1;
        if (textured) hsl = (hsl & 127) | ((textureId & 511) << 7);
        const uPacked = packFloat11(u);
        const a = ((position(x) << 17) | ((uPacked & 63) << 11) | packFloat11(v)) >>> 0;
        const b = (position(-y) | (hsl << 15) | (Number(textured) << 31)) >>> 0;
        priority = priorityIsPacked ? Math.max(0, Math.min(7, priority)) : VertexBuffer.compressPriority(priority);
        const c = ((position(z) << 17) | (alpha << 9) | ((priority & 7) << 6) | (((textureId >> 9) & 1) << 5) | (uPacked >> 6)) >>> 0;
        if (reuseVertex) {
            let key = vertexHash(a, b, c) ^ bias;
            for (;;) {
                const cached = this.vertexIndices.get(key);
                if (cached === undefined) {
                    this.vertexIndices.set(key, this.count);
                    break;
                }
                const k = cached * 3;
                if (this.words[k] === a && this.words[k + 1] === b && this.words[k + 2] === c &&
                    (this.faceBias?.[cached] ?? 0) === bias) return cached;
                key = (key + 1) | 0;
            }
        }
        this.ensureSize(1);
        const index = this.count++;
        if (bias && !this.faceBias) this.faceBias = new Int8Array(this.words.length / 3);
        if (this.faceBias) this.faceBias[index] = bias;
        this.words[index * 3] = a;
        this.words[index * 3 + 1] = b;
        this.words[index * 3 + 2] = c;
        return index;
    }

    static compressPriority(priority) {
        if (priority < 0) return 0;
        if (priority <= 3) return priority;
        if (priority <= 7) return 4 + ((priority - 4) >> 1);
        return 6 + ((priority - 8) >> 1);
    }
}
