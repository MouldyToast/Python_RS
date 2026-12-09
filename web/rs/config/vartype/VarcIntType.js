// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { Type } from "../Type.js";

export class VarcIntType extends Type {
    persist = false;
    arrayType = -1;

    decodeOpcode(opcode, buffer) {
        if (opcode === 2) this.persist = true;
        else if (opcode === 3) this.arrayType = buffer.readUnsignedShort();
    }
}
