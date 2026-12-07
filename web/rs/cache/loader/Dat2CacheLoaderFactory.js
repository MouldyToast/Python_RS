import { ArchiveSeqTypeLoader } from "../../config/seqtype/SeqTypeLoader.js";
import { Dat2SeqFrameLoader } from "../../model/seq/SeqFrameLoader.js";
import { IndexSeqBaseLoader } from "../../model/seq/SeqBaseLoader.js";
import { IndexSkeletalSeqLoader } from "../../model/skeletal/SkeletalSeqLoader.js";
import { ArchiveObjTypeLoader } from "../../config/objtype/ObjTypeLoader.js";
import { CacheIndex } from "../CacheIndex.js";
import { ArchiveIdkTypeLoader } from "../../config/idktype/IdkTypeLoader.js";
import { ArchiveLocTypeLoader } from "../../config/loctype/LocTypeLoader.js";
import { ArchiveNpcTypeLoader } from "../../config/npctype/NpcTypeLoader.js";
import { MapFileLoader } from "../../map/MapFileLoader.js";
import { IndexModelLoader } from "../../model/ModelLoader.js";
import { SpriteTextureLoader } from "../../texture/SpriteTextureLoader.js";

export class Dat2CacheLoaderFactory {
    constructor(indices, configGroups) {
        this.indices = indices;
        this.configIndex = new CacheIndex(2, indices[2], configGroups);
        this.textureBytes = configGroups?.textureBytes;
    }

    getIdkTypeLoader() {
        return this.idkTypeLoader ??= new ArchiveIdkTypeLoader(this.configIndex);
    }

    getObjTypeLoader() {
        return this.objTypeLoader ??= new ArchiveObjTypeLoader(this.configIndex);
    }

    getLocTypeLoader() {
        return this.locTypeLoader ??= new ArchiveLocTypeLoader(this.configIndex);
    }

    getNpcTypeLoader() {
        return this.npcTypeLoader ??= new ArchiveNpcTypeLoader(this.configIndex);
    }

    getMapFileLoader() {
        return this.mapFileLoader ??= new MapFileLoader(new CacheIndex(5, this.indices[5]));
    }

    getSeqTypeLoader() {
        return this.seqTypeLoader ??= ArchiveSeqTypeLoader.fromIndex(this.configIndex);
    }

    getSeqBaseLoader() {
        return this.seqBaseLoader ??= new IndexSeqBaseLoader(new CacheIndex(1, this.indices[1]));
    }

    getSeqFrameLoader() {
        return this.seqFrameLoader ??= new Dat2SeqFrameLoader(
            new CacheIndex(0, this.indices[0]), this.getSeqBaseLoader());
    }

    getSkeletalSeqLoader() {
        return this.skeletalSeqLoader ??= new IndexSkeletalSeqLoader(
            new CacheIndex(22, this.indices[22]), this.getSeqBaseLoader());
    }

    getModelLoader() {
        return this.modelLoader ??= new IndexModelLoader(new CacheIndex(7, this.indices[7]));
    }

    getTextureLoader() {
        return this.textureLoader ??= new SpriteTextureLoader(
            new CacheIndex(9, this.indices[9], {0: this.textureBytes}), new CacheIndex(8, this.indices[8]));
    }
}
