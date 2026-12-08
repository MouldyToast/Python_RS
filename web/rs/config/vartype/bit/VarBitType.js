// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { Type } from "../../Type.js";

export class VarBitType extends Type {
    baseVar;
    startBit;
    endBit;
    decodeOpcode(opcode, buffer) {
        if (opcode === 1) {
            this.baseVar = buffer.readUnsignedShort();
            this.startBit = buffer.readUnsignedByte();
            this.endBit = buffer.readUnsignedByte();
        } else {
            throw new Error("VarBitType: Opcode " + opcode + " not implemented. id: " + this.id);
        }
    }
}
