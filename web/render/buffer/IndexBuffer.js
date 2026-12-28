// Adapted from RSPSApp/tsps (BSD-2-Clause). See web/runelite/LICENSE-TSPS.
export class IndexBuffer {
    count = 0;

    constructor(capacity = 1024) {
        this.array = new Int32Array(Math.max(16, capacity | 0));
    }

    get length() {
        return this.count;
    }

    /** Shortens the list (or empties it with 0); it never grows this way. */
    set length(length) {
        if (!Number.isInteger(length) || length < 0 || length > this.count) {
            throw new RangeError(`IndexBuffer can only be shortened, not set to ${length}`);
        }
        this.count = length;
    }

    get(index) {
        return this.array[index];
    }

    push(index) {
        if (this.count === this.array.length) this.grow(1);
        this.array[this.count++] = index;
    }

    push3(a, b, c) {
        if (this.count + 3 > this.array.length) this.grow(3);
        const array = this.array, at = this.count;
        array[at] = a;
        array[at + 1] = b;
        array[at + 2] = c;
        this.count = at + 3;
    }

    /** Appends `source`, adding `delta` to every index. */
    appendRebased(source, delta) {
        const length = source.length;
        if (this.count + length > this.array.length) this.grow(length);
        const array = this.array;
        let at = this.count;
        for (let i = 0; i < length; i++) array[at++] = source[i] + delta;
        this.count = at;
    }

    /** The indices held, as a view that the next push may leave stale. */
    view(start = 0, end = this.count) {
        return this.array.subarray(start, Math.min(end, this.count));
    }

    /** A copy of the indices held (or of [start, end)), sized exactly, to keep or transfer. */
    slice(start = 0, end = this.count) {
        return this.array.slice(start, Math.min(end, this.count));
    }

    toArray() {
        return Array.from(this.view());
    }

    grow(extra) {
        const next = new Int32Array(Math.max(this.array.length * 2, this.count + extra));
        next.set(this.array.subarray(0, this.count));
        this.array = next;
    }
}
