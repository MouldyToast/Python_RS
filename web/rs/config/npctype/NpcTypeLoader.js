import { GroupCache } from "../../cache/CacheIndex.js";
import { ByteBuffer } from "../../io/ByteBuffer.js";
import { NpcType, getNpcMovementSeqSet, npcTypeHasModel } from "./NpcType.js";

export class ArchiveNpcTypeLoader {
    constructor(index) {
        this.types = new GroupCache(async id => {
            const file = (await index.getArchive(9))?.get(id);
            return ArchiveNpcTypeLoader.decode(file);
        }, 256);
    }

    static decode(file) {
        if (!file) return;
        const buffer = new ByteBuffer(file);
        const type = new NpcType();
        for (let op; (op = buffer.readUnsignedByte()) !== 0;) type.decodeOpcode(op, buffer);
        return type;
    }

    static modelEligibility(files) {
        const eligibility = new Map();
        return id => {
            if (!eligibility.has(id)) {
                eligibility.set(id, npcTypeHasModel(ArchiveNpcTypeLoader.decode(files.get(id))));
            }
            return eligibility.get(id);
        };
    }

    load(id) { return this.types.get(id); }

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
