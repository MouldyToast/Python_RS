import { LocType } from "./LocType.js";

import { ByteBuffer } from "../../io/ByteBuffer.js";
export class ArchiveLocTypeLoader {
    constructor(index) {
        this.index = index;
        this.decoded = new Map();
    }

    async init(signal) {
        this.files ??= await this.index.getArchive(6);
        signal?.throwIfAborted();
    }

    load(id) {
        if (!this.files.has(id)) return;
        if (!this.decoded.has(id)) {
            const type = new LocType(id);
            const b = new ByteBuffer(this.files.get(id));
            for (let op; (op = b.readUnsignedByte()) !== 0;) type.decodeOpcode(op, b);
            type.post();
            this.decoded.set(id, type);
        }
        return this.decoded.get(id);
    }
}
