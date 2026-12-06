import { GroupCache } from "../../cache/CacheIndex.js";
import { ModelData, renderMesh } from "../../model/ModelData.js";

export class NpcModelLoader {
    constructor(modelLoader) {
        this.modelCache = new GroupCache(async type => {
            const response = await fetch(`/scene/npc/${type}/definition.json`);
            if (response.status === 404) return;
            if (!response.ok) throw new Error(`NPC definition ${type}: ${response.status}`);
            const { modelIds, recolorFrom, recolorTo, retextureFrom, retextureTo, ...attributes } = await response.json();
            if (!modelIds.length || modelIds.includes(-1)) return;
            const parts = await Promise.all(modelIds.map(id => modelLoader.getModel(id)));
            if (parts.some(part => !part)) throw new Error(`Incomplete NPC model ${type}`);
            const model = ModelData.merge(parts, parts.length);
            recolorFrom.forEach((from, i) => model.recolor(from, recolorTo[i]));
            retextureFrom.forEach((from, i) => model.retexture(from, retextureTo[i]));
            return { ...attributes, meshes: [renderMesh(model, true)] };
        }, 32);
    }

    getModel(type) { return this.modelCache.get(String(type)); }
}
