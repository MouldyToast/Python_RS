export class BitStream {
    constructor(buffer) {
        this.buffer = buffer;
        this.pos = 0;
    }

    get remaining() { return this.buffer.length * 8 - this.pos; }

    readBits(count) {
        if (count > this.remaining) throw new RangeError("Truncated NPC_INFO");
        let value = 0;
        for (let i = 0; i < count; i++, this.pos++) {
            value = value * 2 + ((this.buffer[this.pos >>> 3] >>> (7 - (this.pos & 7))) & 1);
        }
        return value;
    }

    signed(count) {
        const value = this.readBits(count);
        return value >= 2 ** (count - 1) ? value - 2 ** count : value;
    }

    byte() { return this.readBits(8); }

    readStringCp1252NullTerminated() {
        const bytes = [];
        for (let value; (value = this.byte()) !== 0;) bytes.push(value);
        return new TextDecoder("windows-1252").decode(Uint8Array.from(bytes));
    }

    smart() {
        const first = this.byte();
        return first < 128 ? first : (first - 128) * 256 + this.byte();
    }
}
