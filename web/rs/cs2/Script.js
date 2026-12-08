// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { ByteBuffer } from "../io/ByteBuffer.js";

export class Script {
    id = -1;
    name = null;
    instructions = new Int32Array(0);
    intOperands = new Int32Array(0);
    stringOperands = [];
    longOperands = new BigInt64Array(0);
    intArgCount = 0;
    objArgCount = 0;
    longArgCount = 0;
    localIntCount = 0;
    localObjCount = 0;
    localLongCount = 0;
    switches = null;
}

export const Opcodes = {
    SCONST: 3,
    RETURN: 21,
    POP_INT: 38,
    POP_OBJECT: 39,
    LCONST: 61,
    POP_LONG: 62,
    PUSH_NULL: 63,
};

export function parseScriptFromBytes(id, data) {
    const def = new Script();
    def.id = id;
    const inBuf = new ByteBuffer(data);

    inBuf.offset = data.byteLength - 2;
    const switchLength = inBuf.readUnsignedShort();

    // Revision 243 has long local and argument counts in the fixed footer.
    const endIdx = data.byteLength - 2 - switchLength - 16;
    if (endIdx < 1 || switchLength < 1) throw new Error(`Invalid CS2 footer for script ${id}`);
    inBuf.offset = endIdx;
    const numOpcodes = inBuf.readInt();
    if (numOpcodes < 0 || numOpcodes > Math.floor((endIdx - 1) / 3)) {
        throw new Error(`Invalid CS2 instruction count for script ${id}`);
    }
    const localIntCount = inBuf.readUnsignedShort();
    const localObjCount = inBuf.readUnsignedShort();
    const localLongCount = inBuf.readUnsignedShort();
    const intArgCount = inBuf.readUnsignedShort();
    const objArgCount = inBuf.readUnsignedShort();
    const longArgCount = inBuf.readUnsignedShort();

    const numSwitches = inBuf.readUnsignedByte();
    if (numSwitches > 0) {
        const switches = new Array(numSwitches);
        def.switches = switches;

        for (let i = 0; i < numSwitches; ++i) {
            switches[i] = new Map();

            let count = inBuf.readUnsignedShort();
            while (count-- > 0) {
                const key = inBuf.readInt(); // int from stack is compared to this
                const pcOffset = inBuf.readInt(); // pc jumps by this

                switches[i].set(key, pcOffset);
            }
        }
    }
    if (inBuf.offset !== data.byteLength - 2) throw new Error(`Invalid CS2 switch table for script ${id}`);

    def.localIntCount = localIntCount;
    def.localObjCount = localObjCount;
    def.localLongCount = localLongCount;
    def.intArgCount = intArgCount;
    def.objArgCount = objArgCount;
    def.longArgCount = longArgCount;

    inBuf.offset = 0;
    def.name = inBuf.readString() || undefined;

    const instructions = new Int32Array(numOpcodes);
    const intOperands = new Int32Array(numOpcodes);
    const stringOperands = new Array(numOpcodes).fill(null);
    const longOperands = new BigInt64Array(numOpcodes);

    def.instructions = instructions;
    def.intOperands = intOperands;
    def.stringOperands = stringOperands;
    def.longOperands = longOperands;

    for (let i = 0; i < numOpcodes; i++) {
        const opcode = inBuf.readUnsignedShort();
        instructions[i] = opcode;
        switch (opcode) {
            case Opcodes.SCONST:
                stringOperands[i] = inBuf.readString();
                break;
            case Opcodes.LCONST: {
                const high = inBuf.readInt();
                const low = inBuf.readInt();
                longOperands[i] = (BigInt(high) << 32n) | BigInt(low >>> 0);
                break;
            }
            case Opcodes.RETURN:
            case Opcodes.POP_INT:
            case Opcodes.POP_OBJECT:
            case Opcodes.POP_LONG:
            case Opcodes.PUSH_NULL:
                intOperands[i] = inBuf.readUnsignedByte();
                break;
            default:
                if (opcode < 100) {
                    intOperands[i] = inBuf.readInt();
                } else {
                    intOperands[i] = inBuf.readUnsignedByte();
                }
                break;
        }
    }

    if (inBuf.offset !== endIdx) throw new Error(`Invalid CS2 instruction count for script ${id}`);
    return def;
}
