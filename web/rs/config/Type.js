// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { ByteBuffer } from "../io/ByteBuffer.js";

export class Type {
    constructor(id) {
        this.id = id;
    }

    decode(data) {
        const buffer = new ByteBuffer(data);
        while (buffer.offset < data.byteLength) {
            const opcode = buffer.readUnsignedByte();
            if (opcode === 0) break;
            this.decodeOpcode(opcode, buffer);
        }
    }

    static readParamsMap(buffer, params = new Map()) {
        const count = buffer.readUnsignedByte();
        for (let index = 0; index < count; index++) {
            const isString = buffer.readUnsignedByte() === 1;
            const key = buffer.readMedium();
            params.set(key, isString ? buffer.readString() : buffer.readInt());
        }
        return params;
    }
}
