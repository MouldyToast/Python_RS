// Adapted from RSPSApp/tsps (BSD-2-Clause). See web/runelite/LICENSE-TSPS.
export class PresenceBitset {
    bits;
    shared;
    static forSectorCount(sectorCount, shared) {
        const byteLength = sectorCount + 7 >> 3;
        const buffer = shared && typeof SharedArrayBuffer !== "undefined" ? new SharedArrayBuffer(byteLength) : new ArrayBuffer(byteLength);
        return new PresenceBitset(new Uint8Array(buffer));
    }
    constructor(bits) {
        this.bits = bits;
        this.shared = typeof SharedArrayBuffer !== "undefined" && bits.buffer instanceof SharedArrayBuffer;
    }
    markSectors(startSector, count) {
        for (let s = startSector; s < startSector + count; s++) {
            const idx = s >> 3;
            const mask = 1 << (s & 7);
            if (idx < 0 || idx >= this.bits.length) {
                continue;
            }
            if (this.shared) {
                Atomics.or(this.bits, idx, mask);
            } else {
                this.bits[idx] |= mask;
            }
        }
    }
    hasSectors(startSector, count) {
        const end = startSector + count;
        let s = startSector;
        while (s < end) {
            const idx = s >> 3;
            if (idx < 0 || idx >= this.bits.length) {
                return false;
            }
            const bits = this.shared ? Atomics.load(this.bits, idx) : this.bits[idx];
            if ((s & 7) === 0 && s + 8 <= end) {
                if (bits !== 0xff) {
                    return false;
                }
                s += 8;
                continue;
            }
            if ((bits & 1 << (s & 7)) === 0) {
                return false;
            }
            s++;
        }
        return true;
    }
}
