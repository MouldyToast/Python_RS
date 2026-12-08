// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { Type } from "../Type.js";

export class InvType extends Type {
    size = 0;

    decodeOpcode(opcode, buffer) {
        if (opcode === 2) this.size = buffer.readUnsignedShort();
    }
}
