import { ByteBuffer } from "../../io/ByteBuffer.js";
import { GroupCache } from "../../cache/CacheIndex.js";
import { SkeletalBase } from "../skeletal/SkeletalBase.js";

export class IndexSeqBaseLoader {
    constructor(index) {
        this.bases = new GroupCache(async id => {
            const file = (await index.getArchive(id))?.get(0);
            if (!file) throw new Error(`Missing sequence base ${id}`);
            const buf = new ByteBuffer(file);
            const count = buf.readUnsignedByte();
            const types = Array.from({ length: count }, () => {
                const type = buf.readUnsignedByte();
                return type === 6 ? 2 : type;
            });
            const sizes = types.map(() => buf.readUnsignedByte());
            const labels = sizes.map(length => Array.from({ length }, () => buf.readUnsignedByte()));
            const bones = buf.offset < file.length ? buf.readUnsignedShort() : 0;
            return { baseId: id, types, labels, skeletalBase: bones ? new SkeletalBase(buf, bones) : undefined };
        }, 256);
    }
    load(id) { return this.bases.get(id); }
}
