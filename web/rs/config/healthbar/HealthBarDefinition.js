// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { ByteBuffer } from "../../io/ByteBuffer.js";
import { Type } from "../Type.js";
export class HealthBarDefinition extends Type {
    int1 = 255;
    int2 = 255;
    int3 = -1;
    stepIncrement = 1;
    int5 = 70;
    frontSpriteId = -1;
    backSpriteId = -1;
    width = 30;
    widthPadding = 0;
    decodeOpcode(opcode, buffer) {
        if (opcode === 1) {
            buffer.readUnsignedShort();
        } else if (opcode === 2) {
            this.int1 = buffer.readUnsignedByte();
        } else if (opcode === 3) {
            this.int2 = buffer.readUnsignedByte();
        } else if (opcode === 4) {
            this.int3 = 0;
        } else if (opcode === 5) {
            this.int5 = buffer.readUnsignedShort();
        } else if (opcode === 6) {
            buffer.readUnsignedByte();
        } else if (opcode === 7) {
            this.frontSpriteId = buffer.readBigSmart();
        } else if (opcode === 8) {
            this.backSpriteId = buffer.readBigSmart();
        } else if (opcode === 11) {
            this.int3 = buffer.readUnsignedShort();
        } else if (opcode === 14) {
            this.width = buffer.readUnsignedByte();
        } else if (opcode === 15) {
            this.widthPadding = buffer.readUnsignedByte();
        } else {}
    }
}
