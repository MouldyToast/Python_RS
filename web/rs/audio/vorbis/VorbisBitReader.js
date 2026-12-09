// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
export class VorbisBitReader {
    data;
    byteOffset = 0;
    bitOffset = 0;
    constructor(data){
        this.data = data ?? new Uint8Array(0);
    }
    init(data, offset = 0) {
        this.data = data;
        this.byteOffset = offset;
        this.bitOffset = 0;
    }
    readBits(n) {
        let result = 0;
        let shift = 0;
        while(n >= 8 - this.bitOffset){
            const bitsToRead = 8 - this.bitOffset;
            const mask = (1 << bitsToRead) - 1;
            result += (this.data[this.byteOffset] >> this.bitOffset & mask) << shift;
            this.bitOffset = 0;
            this.byteOffset++;
            shift += bitsToRead;
            n -= bitsToRead;
        }
        if (n > 0) {
            const mask = (1 << n) - 1;
            result += (this.data[this.byteOffset] >> this.bitOffset & mask) << shift;
            this.bitOffset += n;
        }
        return result;
    }
    readBit() {
        const bit = this.data[this.byteOffset] >> this.bitOffset & 1;
        this.bitOffset++;
        this.byteOffset += this.bitOffset >> 3;
        this.bitOffset &= 7;
        return bit;
    }
    readFlag() {
        return this.readBit() !== 0;
    }
    get position() {
        return this.byteOffset;
    }
    get remaining() {
        return this.data.length - this.byteOffset;
    }
}
export const sharedBitReader = new VorbisBitReader();
