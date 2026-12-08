import { ByteBuffer } from "../../io/ByteBuffer.js";
import { SpotAnimType } from "./SpotAnimType.js";

export class ArchiveSpotAnimTypeLoader {
    constructor(index) {
        this.index = index;
    }

    async get(id) {
        const record = (await this.index.getArchive(13))?.get(id);
        if (!record) return;
        const bytes = new ByteBuffer(record);
        const type = new SpotAnimType();
        for (let opcode; (opcode = bytes.readUnsignedByte()) !== 0;) type.decodeOpcode(opcode, bytes);
        return type;
    }
}
