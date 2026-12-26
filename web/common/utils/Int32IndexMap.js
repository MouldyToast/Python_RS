// Adapted from RSPSApp/tsps (BSD-2-Clause). See web/runelite/LICENSE-TSPS.
// Keyed by the X/Z hash of a vertex, with the first matching index as value.
export class Int32IndexMap {
    static EMPTY = -1;
    size = 0;

    constructor(capacity = 64) {
        let length = 16;
        while (length < capacity * 2) length <<= 1;
        this.keyTable = new Int32Array(length);
        this.valueTable = new Int32Array(length).fill(Int32IndexMap.EMPTY);
        this.mask = length - 1;
    }

    slot(key) {
        let slot = Math.imul(key, 0x9e3779b1) & this.mask;
        for (;;) {
            const value = this.valueTable[slot];
            if (value === Int32IndexMap.EMPTY || this.keyTable[slot] === key) return slot;
            slot = (slot + 1) & this.mask;
        }
    }

    get(key) {
        const value = this.valueTable[this.slot(key | 0)];
        return value === Int32IndexMap.EMPTY ? undefined : value;
    }

    has(key) {
        return this.valueTable[this.slot(key | 0)] !== Int32IndexMap.EMPTY;
    }

    set(key, value) {
        if (!Number.isInteger(value) || value < 0 || value > 0x7fffffff) {
            throw new RangeError(`Int32IndexMap holds indices 0..2^31-1, not ${value}`);
        }
        key |= 0;
        let slot = this.slot(key);
        if (this.valueTable[slot] === Int32IndexMap.EMPTY) {
            if ((this.size + 1) * 2 > this.valueTable.length) {
                this.grow();
                slot = this.slot(key);
            }
            this.size++;
            this.keyTable[slot] = key;
        }
        this.valueTable[slot] = value;
        return this;
    }

    /** Empties the map and keeps its tables, so a buffer built again does not reallocate them. */
    clear() {
        if (this.size === 0) return;
        this.valueTable.fill(Int32IndexMap.EMPTY);
        this.size = 0;
    }

    *keys() {
        for (let slot = 0; slot < this.valueTable.length; slot++) {
            if (this.valueTable[slot] !== Int32IndexMap.EMPTY) yield this.keyTable[slot];
        }
    }

    grow() {
        const keys = this.keyTable, values = this.valueTable;
        this.keyTable = new Int32Array(keys.length * 2);
        this.valueTable = new Int32Array(values.length * 2).fill(Int32IndexMap.EMPTY);
        this.mask = this.valueTable.length - 1;
        for (let slot = 0; slot < values.length; slot++) {
            if (values[slot] === Int32IndexMap.EMPTY) continue;
            const target = this.slot(keys[slot]);
            this.keyTable[target] = keys[slot];
            this.valueTable[target] = values[slot];
        }
    }
}
