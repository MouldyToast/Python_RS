import { LocType } from "./LocType.js";

import { ByteBuffer } from "../../io/ByteBuffer.js";
export class ArchiveLocTypeLoader {
    constructor(index) {
        this.index = index;
        this.decoded = new Map();
    }

    async init(signal) {
        if (this.index) {
            this.files ??= await this.index.getArchive(6);
            signal?.throwIfAborted();
            return;
        }
        if (this.types) return;
        const response = await fetch("/scene/loc/instance-types.json", { signal });
        if (!response.ok) throw new Error(`Location definitions: HTTP ${response.status}`);
        this.types = await response.json();
    }

    load(id) {
        if (this.files) {
            if (!this.files.has(id)) return;
            if (!this.decoded.has(id)) {
                const type = new LocType(id);
                const b = new ByteBuffer(this.files.get(id));
                for (let op; (op = b.readUnsignedByte()) !== 0;) type.decodeOpcode(op, b);
                this.decoded.set(id, type);
            }
            return this.decoded.get(id);
        }
        return new LocType(id, this.types[id]);
    }
}
