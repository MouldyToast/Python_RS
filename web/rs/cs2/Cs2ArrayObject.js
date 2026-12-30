// Adapted from TSPS 0f1cc4d6f. See web/LICENSE-cache-model-reader.
export class Cs2ArrayObject {
    static MAX_LENGTH = 5000;

    constructor(valueType, defaultValue, length, capacity = length) {
        if (length < 0 || length > Cs2ArrayObject.MAX_LENGTH) throw new RangeError("Invalid CS2 array length");
        capacity = Math.max(length, capacity);
        if (capacity > Cs2ArrayObject.MAX_LENGTH) throw new RangeError("Invalid CS2 array size");
        this.valueType = valueType;
        this.defaultValue = defaultValue;
        this.values = new Array(capacity).fill(defaultValue);
        this._length = length;
    }

    get length() { return this._length; }

    checkIndex(index) {
        if (index < 0 || index >= this.length) throw new RangeError("Invalid CS2 array index");
    }

    ensureType(value) {
        if (this.valueType === "int" && typeof value !== "number") throw new TypeError("Expected CS2 integer");
    }

    getInt(index) {
        this.checkIndex(index);
        return this.values[index] | 0;
    }

    getObject(index) {
        this.checkIndex(index);
        return this.values[index];
    }

    setAt(index, value) {
        this.checkIndex(index);
        this.ensureType(value);
        this.values[index] = value;
    }

    resize(length) {
        if (length < 0 || length > Cs2ArrayObject.MAX_LENGTH) throw new RangeError("Invalid CS2 array length");
        if (length > this.values.length) this.values.length = length;
        this.values.fill(this.defaultValue, this._length, length);
        this._length = length;
    }

    push(value) {
        if (this.length >= Cs2ArrayObject.MAX_LENGTH) throw new RangeError("Invalid CS2 array push");
        this.ensureType(value);
        this.values[this._length++] = value;
    }

    static intGoesLow(key, pivot, index) {
        const tie = pivot === 2147483647 ? 0 : index & 1;
        return (key | 0) < (pivot | 0) + tie;
    }

    static stringGoesLow(key, pivot, index) {
        return pivot == null || (key != null && (key < pivot || ((index & 1) === 1 && key === pivot)));
    }

    // Equal keys use the source index parity. A stable sort would permute paired slots differently.
    static sortRange(keys, companion, low, high, goesLow) {
        if (low >= high) return;
        const middle = (low + high) >> 1;
        const pivot = keys[middle];
        keys[middle] = keys[high];
        keys[high] = pivot;
        const pivotCompanion = companion?.[middle];
        if (companion) {
            companion[middle] = companion[high];
            companion[high] = pivotCompanion;
        }
        let store = low;
        for (let i = low; i < high; i++) {
            if (!goesLow(keys[i], pivot, i)) continue;
            [keys[i], keys[store]] = [keys[store], keys[i]];
            if (companion) [companion[i], companion[store]] = [companion[store], companion[i]];
            store++;
        }
        keys[high] = keys[store];
        keys[store] = pivot;
        if (companion) {
            companion[high] = companion[store];
            companion[store] = pivotCompanion;
        }
        Cs2ArrayObject.sortRange(keys, companion, low, store - 1, goesLow);
        Cs2ArrayObject.sortRange(keys, companion, store + 1, high, goesLow);
    }

    sortAllWith(optionalPair) {
        if (this.length <= 1) return;
        if (optionalPair && optionalPair.length < this.length) throw new RangeError("Short CS2 sort companion");
        if (this.valueType === "object" && !optionalPair) {
            const sorted = this.values.slice(0, this.length);
            if (sorted.includes(null)) throw new TypeError("Null CS2 sort key");
            sorted.sort((a, b) => a < b ? -1 : a > b ? 1 : 0);
            for (let i = 0; i < sorted.length; i++) this.values[i] = sorted[i];
            return;
        }
        const goesLow = this.valueType === "int" ? Cs2ArrayObject.intGoesLow : Cs2ArrayObject.stringGoesLow;
        Cs2ArrayObject.sortRange(this.values, optionalPair?.values, 0, this.length - 1, goesLow);
    }

    countedRange(start, count) {
        const from = Math.max(0, start);
        const end = (from + count) | 0;
        return [from, count < 0 || end < 0 ? this.length : Math.min(this.length, end)];
    }

    fill(value, start, count) {
        this.ensureType(value);
        const [from, to] = this.countedRange(start, count);
        if (from > to) throw new RangeError("Invalid CS2 array range");
        this.values.fill(value, from, to);
    }

    fillSequence(first, start, count) {
        if (this.valueType !== "int") throw new TypeError("Expected CS2 integer array");
        const [from, to] = this.countedRange(start, count);
        for (let i = from; i < to; i++) this.values[i] = (first + i - from) | 0;
    }

    countMatches(value, start, end) {
        const limit = end < 0 ? this.length : Math.min(this.length, end);
        const target = this.valueType === "int" ? value | 0 : value;
        let matches = 0;
        for (let i = Math.max(0, start); i < limit; i++) {
            if (this.values[i] === target) matches++;
        }
        return matches;
    }

    getArgMax() {
        let index = -1;
        for (let i = 0; i < this.length; i++) {
            if (index >= 0 && this.values[index] == null) throw new TypeError("Null CS2 comparison");
            if (index < 0 || (this.values[i] != null && this.values[i] > this.values[index])) index = i;
        }
        return index;
    }

    getAtOrDefault(index) {
        if (index < 0 || index >= this.length) return this.valueType === "int" ? -1 : "";
        return this.valueType === "int" ? this.getInt(index) : this.getObject(index) ?? "";
    }

    join(separator) {
        return this.values.slice(0, this.length).join(separator);
    }
}

export function createTypedArrayFromCode(typeCode, length, capacity = length) {
    if (typeCode === 115) return new Cs2ArrayObject("object", "", length, capacity);
    return new Cs2ArrayObject("int", typeCode === 105 || typeCode === 49 ? 0 : -1, length, capacity);
}

export function requireCs2ArrayObject(value) {
    if (!(value instanceof Cs2ArrayObject)) throw new TypeError("Expected CS2 array");
    return value;
}

export function popTypedValue(typeCode, intPop, objPop) {
    if (typeCode === 2 || typeCode === 115) return objPop();
    if (typeCode === 0 || typeCode === 49 || typeCode === 105) return intPop();
    if (typeCode === -1) return null;
    throw new Error(`Unsupported CS2 array value type ${typeCode}`);
}
