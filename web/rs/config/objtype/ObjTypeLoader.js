import { ByteBuffer } from "../../io/ByteBuffer.js";
import { ObjType } from "./ObjType.js";

export class ArchiveObjTypeLoader {
    constructor(index) {
        this.index = index;
        this.types = new Map();
    }

    async load(id) {
        const archive = await this.index.getArchive(10);
        return this.resolve(archive, id);
    }

    resolve(archive, id) {
        if (this.types.has(id)) return this.types.get(id);
        const bytes = archive.get(id);
        if (!bytes) return;
        const obj = new ObjType(id);
        const buffer = new ByteBuffer(bytes);
        for (let op; (op = buffer.readUnsignedByte());) obj.decodeOpcode(op, buffer);
        obj.post();
        this.types.set(id, obj);
        try {
            for (const [template, original, generate] of [
                [obj.noteTemplate, obj.note, "genCert"],
                [obj.notedId, obj.unnotedId, "genBought"],
                [obj.placeholderTemplate, obj.placeholder, "genPlaceholder"],
            ]) {
                if (template >= 0) obj[generate](this.resolve(archive, template), this.resolve(archive, original));
            }
        } catch (error) {
            this.types.delete(id);
            throw error;
        }
        return obj;
    }
}
