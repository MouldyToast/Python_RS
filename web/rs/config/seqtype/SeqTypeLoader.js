import { SeqType } from "./SeqType.js";
import { ByteBuffer } from "../../io/ByteBuffer.js";

export class ArchiveSeqTypeLoader {
    constructor(records) {
        this.records = records;
        this.types = new Map();
    }

    static fromIndex(index) {
        const loader = new ArchiveSeqTypeLoader();
        loader.index = index;
        return loader;
    }

    async init() {
        this.records ??= await this.index.getArchive(12);
        return this;
    }

    async get(id) {
        if (!this.records) await this.init();
        if (this.records) return this.load(id);
    }

    load(id) {
        if (this.types.has(id)) {
            const value = this.types.get(id);
            this.types.delete(id);
            this.types.set(id, value);
            return value;
        }
        const record = this.records instanceof Map ? this.records.get(id) : this.records[id];
        if (record == null) return;
        const bytes = typeof record === "string"
            ? Uint8Array.from(atob(record), character => character.charCodeAt(0)) : record;
        const buffer = new ByteBuffer(bytes);
        const type = new SeqType(id);
        while (buffer.offset < buffer.data.byteLength) {
            const opcode = buffer.readUnsignedByte();
            if (!opcode) break;
            type.decodeOpcode(opcode, buffer);
        }
        type.post();
        const playable = type.skeletalId >= 0 ? type.skeletalDuration > 0 : type.frameIds?.length;
        const result = playable ? type : undefined;
        this.types.set(id, result);
        if (this.types.size > 4096) this.types.delete(this.types.keys().next().value);
        return result;
    }
}
