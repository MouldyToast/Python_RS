import { ByteBuffer } from "../../io/ByteBuffer.js";

const fieldSize = {4: 3, 5: 3, 6: 1, 8: 1, 9: 12, 16: 0, 19: 2, 20: 12,
    21: 4, 22: 4, 23: 3, 24: 4, 28: 1, 29: 1, 30: 1};

export class MapElementType {
    spriteId = -1;
    minimapVisible = false;

    constructor(bytes) {
        const b = new ByteBuffer(bytes);
        for (let opcode; (opcode = b.readUnsignedByte()) !== 0;) {
            if (opcode === 1) this.spriteId = b.readBigSmart();
            else if (opcode === 7) this.minimapVisible = (b.readUnsignedByte() & 2) !== 0;
            else if ([2, 18, 25].includes(opcode)) b.readBigSmart();
            else if (opcode === 3 || opcode === 17 || (opcode >= 10 && opcode <= 14)) b.readString();
            else if (opcode === 15) {
                const points = b.readUnsignedByte();
                b.offset += points * 4 + 4;
                const values = b.readUnsignedByte();
                b.offset += values * 4 + points;
            } else if (opcode === 249) {
                for (let n = b.readUnsignedByte(); n > 0; n--) {
                    const string = b.readUnsignedByte();
                    b.offset += 3;
                    if (string) b.readString();
                    else b.offset += 4;
                }
            } else if (fieldSize[opcode] !== undefined) b.offset += fieldSize[opcode];
            else throw new Error("Unknown revision 243 map element opcode " + opcode);
        }
    }
}
