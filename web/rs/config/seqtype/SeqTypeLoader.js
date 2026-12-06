import { SeqType } from "./SeqType.js";
import { ByteBuffer } from "../../io/ByteBuffer.js";

export class ArchiveSeqTypeLoader {
    constructor(records) {
        this.records = records;
        this.types = new Map();
    }

    load(id) {
        if (this.types.has(id)) {
            const value = this.types.get(id);
            this.types.delete(id);
            this.types.set(id, value);
            return value;
        }
        const record = this.records[id];
        if (typeof record !== "string") return;
        const buffer = new ByteBuffer(Uint8Array.from(atob(record), character => character.charCodeAt(0)));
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
