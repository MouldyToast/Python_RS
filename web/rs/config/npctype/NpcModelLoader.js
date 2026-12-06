import { GroupCache } from "../../cache/CacheIndex.js";
import { ModelData } from "../../model/ModelData.js";

// Adapt the merged cache model to the interleaved mesh used by actorGeometry.
function actorMesh(model) {
    const mesh = { vertices: [], faces: [], materials: {}, faceRenderLayers: {},
        skins: [], boneWeights: [], faceSkins: [], faceAlphas: [] };
    for (let i = 0; i < model.verticesCount; i++) {
        mesh.vertices.push(model.verticesX[i], model.verticesY[i], model.verticesZ[i]);
        mesh.skins.push(model.vertexSkins[i]);
        const weights = model.animMayaScales?.[i];
        mesh.boneWeights.push(Array.from(model.animMayaGroups?.[i] ?? [], (bone, j) => [bone, weights[j]]));
    }
    for (let i = 0; i < model.faceCount; i++) {
        const a = model.indices1[i], b = model.indices2[i], c = model.indices3[i];
        const texture = model.faceTextures?.[i] ?? -1;
        const transparency = (model.faceAlphas?.[i] ?? 0) & 255;
        const kind = model.faceRenderTypes?.[i] ?? 0;
        let color = model.faceColors[i];
        if (transparency === 255 || (transparency === 254 && texture !== -1) || (transparency !== 254 && kind === 2))
            (mesh.hiddenFaces ??= {})[i] = true;
        if (kind === 1 || (transparency === 254 && texture === -1)) (mesh.flatFaces ??= {})[i] = true;
        if (transparency === 254 && texture === -1) color = 128;
        if (transparency > 1 && !mesh.hiddenFaces?.[i]) (mesh.faceOpacities ??= {})[i] = 256 - transparency;
        if (texture !== -1) {
            const coord = model.textureCoords?.[i] ?? -1;
            const index = coord & 255;
            mesh.materials[i] = coord !== -1 && model.textureRenderTypes[index] === 0
                ? [texture, model.textureMappingP[index] & 65535, model.textureMappingM[index] & 65535,
                    model.textureMappingN[index] & 65535] : [texture, a, b, c];
        }
        mesh.faces.push(a, b, c, color);
        mesh.faceAlphas.push(transparency);
        mesh.faceSkins.push(model.faceSkins?.[i] ?? -1);
        mesh.faceRenderLayers[i] = (model.faceRenderPriorities?.[i] ?? model.priority) & 255;
    }
    return mesh;
}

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
            return { ...attributes, meshes: [actorMesh(model)] };
        }, 32);
    }

    getModel(type) { return this.modelCache.get(String(type)); }
}
