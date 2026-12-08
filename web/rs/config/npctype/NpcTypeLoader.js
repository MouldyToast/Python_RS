import { GroupCache } from "../../cache/CacheIndex.js";
import { ByteBuffer } from "../../io/ByteBuffer.js";
import { NpcType, getNpcMovementSeqSet, npcTypeHasModel } from "./NpcType.js";

export class ArchiveNpcTypeLoader {
    constructor(index) {
        this.index = index;
        this.types = new GroupCache(async id =>
            ArchiveNpcTypeLoader.decode((await index.getArchive(9))?.get(id), id), 256);
    }

    async init() {
        this.files ??= await this.index.getArchive(9);
        if (!this.files) throw new Error("NPC type archive is unavailable.");
        return this;
    }

    static decode(file, id) {
        if (!file) return;
        const buffer = new ByteBuffer(file);
        const type = new NpcType();
        type.id = id;
        for (let op; (op = buffer.readUnsignedByte()) !== 0;) type.decodeOpcode(op, buffer);
        return type;
    }

    load(id) {
        if (!this.files) return this.types.get(id);
        const {entries, capacity} = this.types;
        if (!entries.has(id)) {
            entries.set(id, ArchiveNpcTypeLoader.decode(this.files.get(id), id));
            if (entries.size > capacity) entries.delete(entries.keys().next().value);
        }
        return entries.get(id);
    }

    async containsForm(parent, id) {
        const pending = [...(parent.transforms ?? [])];
        const seen = new Set();
        while (pending.length) {
            const child = pending.pop();
            if (child === id) return true;
            if (child < 0 || seen.has(child)) continue;
            seen.add(child);
            const type = await this.load(child);
            if (type?.transforms) pending.push(...type.transforms);
        }
        return false;
    }

    async renderDefinition(assetType) {
        const match = /^(\d{1,5})(?:-(\d{1,5}))?$/.exec(assetType);
        if (!match) return;
        const id = Number(match[1]);
        const npc = await this.load(id);
        if (!npcTypeHasModel(npc)) return;
        let parent;
        if (match[2] !== undefined) {
            if (npc.sequences.idle >= 0 || npc.sequences.walk >= 0) return;
            parent = await this.load(Number(match[2]));
            if (!parent || !await this.containsForm(parent, id)) return;
        }
        const {modelIds, recolorFrom, recolorTo, retextureFrom, retextureTo, size, footprintSize, ambient} = npc;
        return {modelIds, recolorFrom, recolorTo, retextureFrom, retextureTo, size, footprintSize, ambient,
            scale: [npc.widthScale, npc.heightScale], contrast: npc.contrast * 5,
            animated: Object.values(getNpcMovementSeqSet(npc, parent)).some(seq => seq >= 0)};
    }
}
