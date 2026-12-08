// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { decodeColumnFields, readColumnTypes } from "./ScriptVarType.js";

export function loadDbRow(id, buffer) {
    const row = {id, tableId: -1, columns: new Map()};
    for (let opcode; (opcode = buffer.readUnsignedByte());) {
        if (opcode === 3) {
            buffer.readUnsignedByte();
            for (let column; (column = buffer.readUnsignedByte()) !== 255;) {
                const types = readColumnTypes(buffer);
                row.columns.set(column, {types, values: decodeColumnFields(buffer, types)});
            }
        } else if (opcode === 4) {
            row.tableId = buffer.readVarInt2();
        } else {
            throw new Error(`Unknown DB row opcode ${opcode} in row ${id}`);
        }
    }
    return row;
}
