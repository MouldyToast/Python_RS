// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
export class ObjModelLoader {
    constructor(modelLoader) {
        this.modelLoader = modelLoader;
        this.modelCache = new Map();
    }

    getModel(obj) {
        if (!this.modelCache.has(obj.id)) {
            if (this.modelCache.size >= 256) this.modelCache.delete(this.modelCache.keys().next().value);
            this.modelCache.set(obj.id, this.loadModel(obj).catch(error => {
                this.modelCache.delete(obj.id);
                throw error;
            }));
        }
        return this.modelCache.get(obj.id);
    }

    async loadModel(obj) {
        const data = await this.modelLoader.getModel(obj.model);
        if (!data) return;
        if (obj.resizeX !== 128 || obj.resizeY !== 128 || obj.resizeZ !== 128) {
            data.resize(obj.resizeX, obj.resizeY, obj.resizeZ);
        }
        for (let i = 0; i < (obj.recolorFrom?.length ?? 0); i++) {
            data.recolor(obj.recolorFrom[i], obj.recolorTo[i]);
        }
        for (let i = 0; i < (obj.retextureFrom?.length ?? 0); i++) {
            data.retexture(obj.retextureFrom[i], obj.retextureTo[i]);
        }
        const model = data.light(obj.ambient + 64, obj.contrast + 768, -50, -10, -50);
        model.height = 0;
        for (const y of model.verticesY) model.height = Math.max(model.height, -y);
        return model;
    }
}
