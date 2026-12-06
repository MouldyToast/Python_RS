import { Model } from "../../model/Model.js";
import { ModelData } from "../../model/ModelData.js";

export class LocModelLoader {
    constructor(modelLoader) {
        this.modelLoader = modelLoader;
        this.entityCache = new Map();
        this.modelCache = new Map();
    }

    async getLocModelData(locType, type, rotation) {
        const ids = locType.models?.[type];
        if (!ids?.length) return;
        const mirrored = locType.isRotated || (type === 2 && rotation > 3);
        const parts = await Promise.all(ids.map(async id => {
            const part = await this.modelLoader.getModel(id);
            if (part && mirrored) part.mirror();
            return part;
        }));
        if (parts.some(part => !part)) return;
        const model = parts.length === 1 ? parts[0] : ModelData.merge(parts, parts.length);
        const diagonalDecoration = type === 4 && rotation > 3;
        if (diagonalDecoration) {
            model.rotate(256);
            model.translate(45, 0, -45);
        }
        rotation &= 3;
        model.hdUvOrientation = rotation * 512 + (diagonalDecoration ? 256 : 0);
        if (rotation === 1) model.rotate90();
        if (rotation === 2) model.rotate180();
        if (rotation === 3) model.rotate270();
        for (const [from, to] of locType.recolor ?? []) model.recolor(from, to);
        for (const [from, to] of locType.retexture ?? []) model.retexture(from, to);
        if (locType.resize) model.resize(...locType.resize);
        if (locType.offset) model.translate(...locType.offset);
        return model;
    }

    async getModel(locType, type, rotation, contourGroundInfo) {
        const key = (locType.id * 64 + type) * 8 + rotation;
        let model = this.entityCache.get(key);
        if (!model) {
            model = await this.buildModel(locType, type, rotation);
            if (!model) return;
            if (locType.id !== undefined) {
                this.entityCache.set(key, model);
                if (this.entityCache.size > 512) this.entityCache.delete(this.entityCache.keys().next().value);
            }
        }
        if (locType.mergeNormals) {
            model = Object.assign(new ModelData(), model);
            model.faceRenderTypes = model.faceRenderTypes?.slice();
        }
        if (locType.contourGroundType && contourGroundInfo) {
            const {heightMap, heightMapAbove, entityX, entityY, entityZ} = contourGroundInfo;
            model = model.contourGround(locType.contourGroundType, locType.contourGroundParam,
                heightMap, heightMapAbove, entityX, entityY, entityZ);
        }
        return model;
    }

    async getModelAnimated(locType, type, rotation, seqId, frame, contourGroundInfo) {
        if (seqId !== -1 && frame !== -1) throw new Error("Location animation frames are not implemented");
        const key = (locType.id * 64 + type) * 8 + rotation;
        let model = this.modelCache.get(key);
        if (!model) {
            const data = await this.getLocModelData(locType, type, rotation);
            if (!data) return;
            model = Model.copyAnimated(data.light(64 + (locType.ambient ?? 0),
                768 + (locType.contrast ?? 0), -50, -10, -50));
            this.modelCache.set(key, model);
            if (this.modelCache.size > 512) this.modelCache.delete(this.modelCache.keys().next().value);
        }
        if (type === 10 && rotation > 3) {
            model = Model.copyAnimated(model);
            model.rotate(256);
            model.hdUvOrientation += 256;
        }
        if (locType.contourGroundType && contourGroundInfo) {
            const {heightMap, heightMapAbove, entityX, entityY, entityZ} = contourGroundInfo;
            model = model.contourGround(locType.contourGroundType, locType.contourGroundParam,
                heightMap, heightMapAbove, entityX, entityY, entityZ);
        }
        return model;
    }

    async buildModel(locType, type, rotation) {
        const model = await this.getLocModelData(locType, type, rotation);
        if (model && type === 10 && rotation > 3) {
            model.rotate(256);
            model.hdUvOrientation += 256;
        }
        if (!model) return;
        const ambient = 64 + (locType.ambient ?? 0);
        const contrast = 768 + (locType.contrast ?? 0);
        if (locType.mergeNormals) {
            model.ambient = ambient;
            model.contrast = contrast;
            model.calculateVertexNormals();
            return model;
        }
        return model.light(ambient, contrast, -50, -10, -50);
    }
}
