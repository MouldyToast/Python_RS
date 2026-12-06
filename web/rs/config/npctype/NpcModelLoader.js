import { GroupCache } from "../../cache/CacheIndex.js";
import { ModelData, renderMesh } from "../../model/ModelData.js";
import { npcTypeHasModel } from "./NpcType.js";

export class NpcModelLoader {
    constructor(modelLoader, npcTypeLoader) {
        // The visible type owns the bind mesh. An inherited movement set belongs to the appearance.
        this.modelCache = new GroupCache(async id => {
            const definition = await npcTypeLoader.renderDefinition(id);
            if (!npcTypeHasModel(definition)) return;
            const { modelIds, recolorFrom, recolorTo, retextureFrom, retextureTo, ...attributes } = definition;
            const parts = await Promise.all(modelIds.map(modelId => modelLoader.getModel(modelId)));
            if (parts.some(part => !part)) throw new Error(`Incomplete NPC model ${id}`);
            const model = ModelData.merge(parts, parts.length);
            recolorFrom.forEach((from, i) => model.recolor(from, recolorTo[i]));
            retextureFrom.forEach((from, i) => model.retexture(from, retextureTo[i]));
            return { ...attributes, meshes: [renderMesh(model, true)] };
        }, 32);
        this.inheritedMovement = new GroupCache(async key => {
            const definition = await npcTypeLoader.renderDefinition(key);
            return definition?.animated;
        }, 32);
    }

    async getModel(type) {
        const key = String(type);
        const separator = key.indexOf("-");
        if (separator < 0) return this.modelCache.get(key);
        const animated = await this.inheritedMovement.get(key);
        if (animated === undefined) return;
        const base = await this.modelCache.get(key.slice(0, separator));
        if (base) return {...base, animated};
    }
}
