// Adapted from TSPS 336722dc. See web/LICENSE-cache-model-reader.
import { ModelData } from "../rs/model/ModelData.js";

// JS5 model archives arrive asynchronously. A pending entry must never
// publish just the first part, or overwrite a newer speaker's widget.
export class ChatheadFactory {
    cache = new Map();

    constructor(modelLoader, textureLoader, requestRender) {
        this.modelLoader = modelLoader;
        this.textureLoader = textureLoader;
        this.requestRender = requestRender;
    }

    get(npcType) {
        if (!npcType?.chatheadModelIds?.length) return;
        return this.cached(npcType.id, npcType);
    }

    cached(key, source) {
        const known = this.cache.get(key);
        if (known && !(known.retryAt <= performance.now())) return known.model;
        const entry = {};
        this.cache.set(key, entry);
        if (this.cache.size > 32) this.cache.delete(this.cache.keys().next().value);
        this.build(source).then(async model => {
            if (model?.faceTextures) {
                model.textures = new Map();
                await Promise.all(Array.from(new Set(model.faceTextures), async id => {
                    if (id >= 0) model.textures.set(id, await this.textureLoader.getTexture(id));
                }));
            }
            if (this.cache.get(key) !== entry) return;
            entry.model = model;
            if (model) this.requestRender();
        }).catch(error => {
            entry.retryAt = performance.now() + 3000;
            console.warn("Could not load dialogue portrait", error);
        });
    }

    async build(npcType) {
        const parts = await Promise.all(npcType.chatheadModelIds.map(id => this.modelLoader.getModel(id)));
        if (parts.some(part => !part)) throw new Error("Incomplete NPC portrait " + npcType.id);
        const merged = ModelData.merge(parts, parts.length);
        for (const [i, from] of npcType.recolorFrom.entries()) merged.recolor(from, npcType.recolorTo[i]);
        for (const [i, from] of npcType.retextureFrom.entries()) merged.retexture(from, npcType.retextureTo[i]);
        const model = merged.light(npcType.ambient + 64, npcType.contrast * 5 + 850, -30, -50, -30);
        if (npcType.widthScale !== 128 || npcType.heightScale !== 128) {
            for (let i = 0; i < model.verticesCount; i++) {
                model.verticesX[i] = Math.trunc(model.verticesX[i] * npcType.widthScale / 128);
                model.verticesY[i] = Math.trunc(model.verticesY[i] * npcType.heightScale / 128);
                model.verticesZ[i] = Math.trunc(model.verticesZ[i] * npcType.widthScale / 128);
            }
        }
        return model;
    }

    clear() {
        this.cache.clear();
    }
}
