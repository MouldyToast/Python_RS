// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { Type } from "../Type.js";

export class StructType extends Type {
    params;
    decodeOpcode(opcode, buffer) {
        if (opcode === 249) {
            this.params = Type.readParamsMap(buffer, this.params);
        }
    }
}
