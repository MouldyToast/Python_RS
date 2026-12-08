// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { decodeColumnFields, readColumnTypes } from "./ScriptVarType.js";

export function loadDbTable(id, buffer) {
    const columns = new Map();
    for (let opcode; (opcode = buffer.readUnsignedByte());) {
        if (opcode !== 1) throw new Error(`Unknown DB table opcode ${opcode} in table ${id}`);
        buffer.readUnsignedByte();
        for (let settings; (settings = buffer.readUnsignedByte()) !== 255;) {
            const types = readColumnTypes(buffer);
            columns.set(settings & 127, {
                types,
                values: settings & 128 ? decodeColumnFields(buffer, types) : [],
            });
        }
    }
    return columns;
}
