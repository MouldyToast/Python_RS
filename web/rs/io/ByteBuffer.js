export class ByteBuffer {
    constructor(bytes) {
        this.data = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
        this.offset = 0;
    }
    readUnsignedByte() { return this.data.getUint8(this.offset++); }
    readByte() { return this.data.getInt8(this.offset++); }
    readUnsignedShort() {
        const value = this.data.getUint16(this.offset);
        this.offset += 2;
        return value;
    }
    readInt() {
        const value = this.data.getInt32(this.offset);
        this.offset += 4;
        return value;
    }
    readString() {
        while (this.readUnsignedByte() !== 0) { /* skip unused debug name */ }
    }
}
