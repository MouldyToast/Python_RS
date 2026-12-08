// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
export const isStringType = type => type === 36 || type === 42;

export function readColumnTypes(buffer) {
    return Array.from({length: buffer.readUnsignedByte()}, () => buffer.readUnsignedSmart());
}

export function decodeColumnFields(buffer, types) {
    const count = buffer.readUnsignedSmart();
    const values = [];
    for (let field = 0; field < count; field++) {
        for (const type of types) values.push(isStringType(type) ? buffer.readString() : buffer.readInt());
    }
    return values;
}
