export class ByteBuffer {
    constructor(bytes) {
        this.data = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
        this.offset = 0;
    }
    readUnsignedByte() { return this.data.getUint8(this.offset++); }
    readUnsignedBytes(length) {
        if (length < 0 || this.offset + length > this.data.byteLength) throw new RangeError("Invalid byte range");
        const result = new Uint8Array(this.data.buffer, this.data.byteOffset + this.offset, length);
        this.offset += length;
        return result;
    }
    readByte() { return this.data.getInt8(this.offset++); }
    readUnsignedShort() {
        const value = this.data.getUint16(this.offset);
        this.offset += 2;
        return value;
    }
    readBigSmart() {
        if (this.data.getInt8(this.offset) < 0) return this.readInt() & 0x7fffffff;
        const value = this.readUnsignedShort();
        return value === 32767 ? -1 : value;
    }
    readMedium() {
        return (this.readUnsignedByte() << 16) | (this.readUnsignedByte() << 8) | this.readUnsignedByte();
    }
    readUnsignedSmart() {
        return this.data.getUint8(this.offset) < 128
            ? this.readUnsignedByte() : this.readUnsignedShort() - 32768;
    }
    readSmart3() {
        let total = 0;
        let part;
        do {
            part = this.readUnsignedSmart();
            total += part;
        } while (part === 32767);
        return total;
    }
    readSmart2() {
        return this.data.getUint8(this.offset) < 128
            ? this.readUnsignedByte() - 64 : this.readUnsignedShort() - 49152;
    }
    readShort() {
        const value = this.data.getInt16(this.offset);
        this.offset += 2;
        return value;
    }
    readFloat() {
        const value = this.data.getFloat32(this.offset);
        this.offset += 4;
        return value;
    }
    readInt() {
        const value = this.data.getInt32(this.offset);
        this.offset += 4;
        return value;
    }
    readLong() {
        const value = this.data.getBigInt64(this.offset);
        this.offset += 8;
        return value;
    }
    readVarInt() {
        let value = 0;
        for (let count = 0; count < 5; count++) {
            const byte = this.readUnsignedByte();
            value = (value << 7) | (byte & 127);
            if (byte < 128) return value;
        }
        throw new RangeError("Invalid variable-length integer");
    }
    readVarInt2() {
        let value = 0;
        for (let shift = 0; shift < 32; shift += 7) {
            const byte = this.readUnsignedByte();
            value |= (byte & 127) << shift;
            if (byte < 128) return value;
        }
        throw new RangeError("Invalid packed integer");
    }
    readString() {
        let value = "";
        for (let byte; (byte = this.readUnsignedByte()) !== 0;) value += String.fromCharCode(byte);
        return value;
    }
}
