import { ArchiveWorldEntityTypeLoader } from "../../config/worldentitytype/WorldEntityTypeLoader.js";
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
import { ArchiveTypeLoader } from "../../config/TypeLoader.js";
import { DbRepository } from "../../config/db/DbRepository.js";
import { InvType } from "../../config/invtype/InvType.js";
import { EnumType } from "../../config/enumtype/EnumType.js";
import { ParamType } from "../../config/paramtype/ParamType.js";
import { StructType } from "../../config/structtype/StructType.js";
import { VarBitType } from "../../config/vartype/bit/VarBitType.js";

import { VarcIntType } from "../../config/vartype/VarcIntType.js";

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

    getWorldEntityTypeLoader() {
        return this.worldEntityTypeLoader ??= this.configIndex.getArchive(72)
            .then(archive => new ArchiveWorldEntityTypeLoader(archive));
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

    getVarBitTypeLoader() {
        return this.varBitLoader ??= this.configIndex.getArchive(14)
            .then(archive => new ArchiveTypeLoader(VarBitType, archive));
    }

    getVarcIntTypeLoader() {
        return this.varcIntLoader ??= this.configIndex.getArchive(19)
            .then(archive => new ArchiveTypeLoader(VarcIntType, archive));
    }

    async getCs2TypeLoaders() {
        const config = [5, 8, 10, 11, 34].map(group => this.configIndex.getArchive(group));
        const [inventories, enums, objects, params, structs, varBitTypeLoader] =
            await Promise.all([...config, this.getVarBitTypeLoader()]);
        const objectLoader = this.getObjTypeLoader();
        return {
            invTypeLoader: new ArchiveTypeLoader(InvType, inventories),
            enumTypeLoader: new ArchiveTypeLoader(EnumType, enums),
            paramTypeLoader: new ArchiveTypeLoader(ParamType, params),
            varBitTypeLoader,
            structTypeLoader: new ArchiveTypeLoader(StructType, structs),
            objTypeLoader: {load: id => objectLoader.resolve(objects, id)},
        };
    }

    getDbRepository() {
        return this.dbRepository ??= DbRepository.load(this.configIndex);
    }
}
