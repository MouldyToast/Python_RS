import { renderMesh } from "../../model/ModelData.js";
import palettes from "./PlayerDesignColors.json" with {type: "json"};

// PlayerComposition recolours the merged kit and equipment model before lighting.
export function applyBodyColors(mesh, colors) {
    function recolor(from, to) {
        const source = from & 0xffff;
        const target = to & 0xffff;
        if (source === target) return;
        for (let i = 3; i < mesh.faces.length; i += 4) {
            if (mesh.faces[i] === source) mesh.faces[i] = target;
        }
    }
    for (let part = 0; part < 5; part++) {
        const index = colors[part] ?? 0;
        const primary = palettes.PLAYER_BODY_RECOLOR_TO_1[part][index];
        const secondary = palettes.PLAYER_BODY_RECOLOR_TO_2[part][index];
        if (primary !== undefined) recolor(palettes.PLAYER_BODY_RECOLOR_FROM_1[part], primary);
        if (secondary !== undefined) recolor(palettes.PLAYER_BODY_RECOLOR_FROM_2[part], secondary);
    }
}

export class PlayerModelLoader {
    constructor(idkTypeLoader, modelLoader) {
        this.idkTypeLoader = idkTypeLoader;
        this.modelLoader = modelLoader;
    }

    async buildStaticModel(kits, colors) {
        const parts = await Promise.all(kits.map(async (id, part) => {
            const kit = await this.idkTypeLoader.load(id);
            return Promise.all(kit.modelIds.map(async modelId => {
                const model = await this.modelLoader.getModel(modelId);
                for (const [from, to] of kit.recolors) model.recolor(from, to);
                for (const [from, to] of kit.retextures) model.retexture(from, to);
                const mesh = renderMesh(model);
                applyBodyColors(mesh, colors);
                if (part !== 2) mesh.renderLayer = part >= 5 ? 0 : 7;
                return mesh;
            }));
        }));
        const torso = parts[2];
        const meshes = parts.flat();
        const perFace = meshes.some(mesh => mesh.facePriorities) ||
            new Set(meshes.map(mesh => mesh.priority ?? 0)).size > 1;
        const priorities = new Set();
        for (const mesh of torso) {
            const faces = Object.values(mesh.facePriorities ?? {});
            for (const priority of faces) priorities.add(priority);
            if (faces.length < mesh.faces.length / 4)
                priorities.add(perFace && !mesh.facePriorities ? mesh.priority ?? 0 : 0);
        }
        const ordered = [...priorities].sort((a, b) => a - b);
        const layers = new Map(ordered.map((p, i) => [p, i === ordered.length - 1 ? 3 : Math.min(i, 2)]));
        for (const mesh of torso) {
            mesh.renderLayer = layers.get(perFace && !mesh.facePriorities ? mesh.priority ?? 0 : 0) ?? 0;
            mesh.faceRenderLayers = Object.fromEntries(Object.entries(mesh.facePriorities ?? {})
                .map(([face, p]) => [face, layers.get(p)]));
        }
        return meshes;
    }
}
