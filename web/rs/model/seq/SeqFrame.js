import { ByteBuffer } from "../../io/ByteBuffer.js";

export class Dat2SeqFrame {
    static async load(baseLoader, file) {
        const buf = new ByteBuffer(file);
        const base = await baseLoader.load(buf.readUnsignedShort());
        const count = buf.readUnsignedByte();
        const values = new ByteBuffer(file);
        values.offset = buf.offset + count;
        let origin = -1, lastOrigin = -1;
        const transforms = [];
        for (let i = 0; i < count; i++) {
            const type = base.types[i];
            if (type === 0) origin = i;
            const flag = buf.readUnsignedByte();
            if (!flag) continue;
            if (type === 0) lastOrigin = i;
            else if (type >= 1 && type <= 3 && origin > lastOrigin) {
                transforms.push([origin, [0, 0, 0]]);
                lastOrigin = origin;
            }
            const neutral = type === 3 || type === 10 ? 128 : 0;
            transforms.push([i, [1, 2, 4].map(bit => flag & bit ? values.readSmart2() : neutral)]);
        }
        if (count && values.offset !== file.length) throw new Error("Mismatched frame length");
        return { baseId: base.baseId, types: base.types, labels: base.labels, transforms };
    }
}
