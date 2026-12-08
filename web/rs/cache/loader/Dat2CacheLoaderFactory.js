import { ArchiveSeqTypeLoader } from "../../config/seqtype/SeqTypeLoader.js";
import { Dat2SeqFrameLoader } from "../../model/seq/SeqFrameLoader.js";
import { IndexSeqBaseLoader } from "../../model/seq/SeqBaseLoader.js";
import { IndexSkeletalSeqLoader } from "../../model/skeletal/SkeletalSeqLoader.js";
import { ArchiveObjTypeLoader } from "../../config/objtype/ObjTypeLoader.js";
import { CacheIndex } from "../CacheIndex.js";
import { ArchiveIdkTypeLoader } from "../../config/idktype/IdkTypeLoader.js";
import { ArchiveLocTypeLoader } from "../../config/loctype/LocTypeLoader.js";
import { ArchiveNpcTypeLoader } from "../../config/npctype/NpcTypeLoader.js";
import { ArchiveSpotAnimTypeLoader } from "../../config/spotanimtype/SpotAnimTypeLoader.js";
import { MapFileLoader } from "../../map/MapFileLoader.js";
import { IndexModelLoader } from "../../model/ModelLoader.js";
import { SpriteTextureLoader } from "../../texture/SpriteTextureLoader.js";

export class Dat2CacheLoaderFactory {
    constructor(indices, configGroups, fetchGroup) {
        this.indices = indices;
        this.fetchGroup = fetchGroup;
        this.configIndex = this.createIndex(2, configGroups);
        this.textureBytes = configGroups?.textureBytes;
    }

    createIndex(id, preloaded) {
        return new CacheIndex(id, this.indices[id], preloaded, undefined, this.fetchGroup);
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
        return this.mapFileLoader ??= new MapFileLoader(this.createIndex(5));
    }

    getSeqTypeLoader() {
        return this.seqTypeLoader ??= ArchiveSeqTypeLoader.fromIndex(this.configIndex);
    }

    getSpotAnimTypeLoader() {
        return this.spotAnimTypeLoader ??= new ArchiveSpotAnimTypeLoader(this.configIndex);
    }

    getSeqBaseLoader() {
        return this.seqBaseLoader ??= new IndexSeqBaseLoader(this.createIndex(1));
    }

    getSeqFrameLoader() {
        return this.seqFrameLoader ??= new Dat2SeqFrameLoader(
            this.createIndex(0), this.getSeqBaseLoader());
    }

    getSkeletalSeqLoader() {
        return this.skeletalSeqLoader ??= new IndexSkeletalSeqLoader(
            this.createIndex(22), this.getSeqBaseLoader());
    }

    getModelLoader() {
        return this.modelLoader ??= new IndexModelLoader(this.createIndex(7));
    }

    getTextureLoader() {
        return this.textureLoader ??= new SpriteTextureLoader(
            this.createIndex(9, {0: this.textureBytes}), this.createIndex(8));
    }
}
