import { ModelData, renderMesh } from "../../model/ModelData.js";
import palettes from "./PlayerDesignColors.json" with {type: "json"};

// PlayerComposition recolours the merged kit and equipment model before lighting.
export function applyBodyColors(mesh, colors) {
    function recolor(from, to) {
        if (mesh.recolor) return mesh.recolor(from & 0xffff, to & 0xffff);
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

const compositionSlotToKitPart = {4: 2, 6: 3, 7: 5, 8: 0, 9: 4, 10: 6, 11: 1};
const equipmentSlots = new Set([0, 1, 2, 3, 4, 5, 7, 9, 10]);
const defaultMaleKits = [0, 10, 18, 26, 33, 36, 42];

function capeLayerByPriority(priorities) {
    const upper = [...new Set(priorities)].filter(p => p > 2).sort((a, b) => a - b);
    const first = upper.length === 3 ? 4 : upper.length > 3 ? 5 : 6;
    return new Map(upper.map((p, i) => [p, upper.length === 1 ? 7 :
        Math.round(first + i * (7 - first) / (upper.length - 1))]));
}

function bodyLayers(priorities) {
    const ordered = [...new Set(priorities)].sort((a, b) => a - b);
    return new Map(ordered.map((p, i) => [p, i === ordered.length - 1 ? 3 : Math.min(i, 2)]));
}

function renderLayers(parts) {
    const torso = parts.filter(part => part.layer === null);
    const perFace = parts.some(({model}) => model.faceRenderPriorities) ||
        new Set(parts.map(({model}) => model.priority)).size > 1;
    const priorities = new Set();
    for (const {model} of torso) {
        for (const p of model.faceRenderPriorities ?? [perFace ? model.priority : 0]) priorities.add(p);
    }
    const torsoLayers = bodyLayers(priorities);
    return parts.map(({model, layer, composition}) => {
        const priorities = model.faceRenderPriorities;
        const layers = new Uint8Array(model.faceCount);
        if (composition === 1 && priorities) {
            const bands = capeLayerByPriority(priorities);
            return layers.map((_, i) => bands.get(priorities[i]) ?? 0);
        }
        if (composition === 4 && layer === 0 && priorities) {
            const bands = bodyLayers(priorities);
            return layers.map((_, i) => bands.get(priorities[i]));
        }
        if (layer !== null) return layers.fill(layer);
        return layers.map((_, i) => torsoLayers.get(priorities?.[i] ?? (perFace ? model.priority : 0)));
    });
}

export class PlayerModelLoader {
    constructor(idkTypeLoader, modelLoader, objTypeLoader) {
        this.idkTypeLoader = idkTypeLoader;
        this.modelLoader = modelLoader;
        this.objTypeLoader = objTypeLoader;
        this.defaultKitsCache = new Map();
    }

    async getDefaultKitsForGender(gender) {
        if (this.defaultKitsCache.has(gender)) return this.defaultKitsCache.get(gender);
        const defaults = Array(7).fill(-1);
        let head = -1, jaw = -1;
        for (const id of await this.idkTypeLoader.ids()) {
            const kit = await this.idkTypeLoader.load(id);
            const part = kit.bodyPartyId - 7 * gender;
            if (part >= 0 && part < 7 && !kit.nonSelectable && defaults[part] < 0) defaults[part] = id;
            if (part === 0 && id > 0 && head < 0) head = id;
            if (part === 1 && jaw < 0) jaw = id;
        }
        if (defaults[0] <= 0 && head >= 0) defaults[0] = head;
        if (defaults[1] < 0) defaults[1] = jaw;
        if (gender === 1) defaults[1] = 296;
        this.defaultKitsCache.set(gender, defaults);
        return defaults;
    }

    async kitModels(kits) {
        const parts = await Promise.all(kits.map(async (id, part) => {
            if (id < 0) return [];
            const kit = await this.idkTypeLoader.load(id);
            if (!kit) return [];
            return Promise.all(kit.modelIds.map(async modelId => {
                const model = await this.modelLoader.getModel(modelId);
                if (!model) throw new Error("Missing kit model " + modelId);
                for (const [from, to] of kit.recolors) model.recolor(from, to);
                for (const [from, to] of kit.retextures) model.retexture(from, to);
                return {model, layer: part === 2 ? null : part >= 5 ? 0 : 7};
            }));
        }));
        return parts.flat();
    }

    async buildStaticModel(kits = defaultMaleKits, colors = []) {
        const parts = await this.kitModels(kits);
        const layers = renderLayers(parts);
        return parts.map(({model, layer}, i) => {
            const mesh = renderMesh(model);
            applyBodyColors(mesh, colors);
            if (layer === null) mesh.faceRenderLayers = layers[i];
            else mesh.renderLayer = layer;
            return mesh;
        });
    }

    async wornModels({obj, slot, composition}, gender) {
        const ids = gender ? [obj.femaleModel, obj.femaleModel1, obj.femaleModel2]
            : [obj.maleModel, obj.maleModel1, obj.maleModel2];
        return Promise.all(ids.filter(id => id >= 0).map(async id => {
            const model = await this.modelLoader.getModel(id);
            if (!model) throw new Error("Missing worn model " + id);
            if (obj.resizeX !== 128 || obj.resizeY !== 128 || obj.resizeZ !== 128)
                model.resize(obj.resizeX, obj.resizeY, obj.resizeZ);
            for (const [i, from] of (obj.recolorFrom ?? []).entries()) model.recolor(from, obj.recolorTo[i]);
            for (const [i, from] of (obj.retextureFrom ?? []).entries()) model.retexture(from, obj.retextureTo[i]);
            const offsets = gender ? [obj.womanwearXOff, obj.womanwearYOff, obj.womanwearZOff]
                : [obj.manwearXOff, obj.manwearYOff, obj.manwearZOff];
            if (offsets.some(Boolean)) model.translate(...offsets);
            return {model, composition, layer: [4, 7, 10].includes(slot) ? 0 : slot === 2 ? 5 : 7};
        }));
    }

    async buildStaticModelFromEquipment(key) {
        const [equipment, genderText, kitText, colorText] = key.split("~");
        const gender = Number(genderText ?? 0);
        const kits = kitText ? kitText.split(",").map(Number) : defaultMaleKits.slice();
        const colors = colorText?.split(",").map(Number) ?? [];
        const ids = equipment === "default" ? [] : equipment.split(",").map(Number);
        const objects = await Promise.all(ids.map(id => id >= 0 ? this.objTypeLoader.load(id) : undefined));
        const hidden = new Set();
        const extras = [];
        for (const [composition, obj] of objects.entries()) {
            if (!obj) continue;
            for (const slot of [obj.wearPos2, obj.wearPos3]) {
                if (slot in compositionSlotToKitPart) hidden.add(compositionSlotToKitPart[slot]);
            }
            let slot = obj.params?.get(1564) ?? obj.wearPos;
            if (!equipmentSlots.has(slot) && ![11, 12, 13].includes(slot)) slot = composition;
            if ([6, 8, 11].includes(composition)) {
                hidden.add(compositionSlotToKitPart[composition]);
                slot = 11;
            } else {
                if (!equipmentSlots.has(slot)) continue;
                if ([4, 7, 9, 10].includes(slot)) hidden.add(compositionSlotToKitPart[slot]);
            }
            const order = slot === 2 ? 4 : slot === 4 ? 2 : slot;
            extras.push({obj, slot, order, composition});
        }
        for (let part = 0; part < kits.length; part++) {
            if (hidden.has(part)) kits[part] = -1;
            else if (kits[part] < 0) kits[part] = (await this.getDefaultKitsForGender(gender))[part];
        }
        extras.sort((a, b) => a.order - b.order);
        const [body, worn] = await Promise.all([
            this.kitModels(kits),
            Promise.all(extras.map(extra => this.wornModels(extra, gender))),
        ]);
        const parts = body.concat(worn.flat());
        const merged = ModelData.merge(parts.map(part => part.model), parts.length);
        const mesh = renderMesh(merged, true);
        mesh.faceRenderLayers = new Uint8Array(merged.faceCount);
        let offset = 0;
        for (const [i, layers] of renderLayers(parts).entries()) {
            mesh.faceRenderLayers.set(layers, offset);
            // Worn top-layer items keep their base tied with surrounding kits.
            // Only higher priority details lift, by at most three ranks.
            const {model, layer, composition} = parts[i];
            if (layer === 7 && composition !== undefined && composition !== 1 && model.faceRenderPriorities) {
                const ordered = [...new Set(model.faceRenderPriorities)].sort((a, b) => a - b);
                if (ordered.length > 1) {
                    mesh.faceDecalRanks ??= new Uint8Array(merged.faceCount);
                    const ranks = new Map(ordered.map((p, rank) => [p, Math.min(rank, 3)]));
                    for (let f = 0; f < layers.length; f++) {
                        mesh.faceDecalRanks[offset + f] = ranks.get(model.faceRenderPriorities[f]);
                    }
                }
            }
            offset += layers.length;
        }
        // Keep the cache's skin designation before the appearance palette changes the colour.
        const skinColor = palettes.PLAYER_BODY_RECOLOR_FROM_1[4] & 0xffff;
        mesh.skinFaces = Uint8Array.from({length: merged.faceCount}, (_, face) =>
            !mesh.materials[face] && mesh.faces[face * 4 + 3] === skinColor ? 1 : 0);
        applyBodyColors(mesh, colors);
        return mesh;
    }
}
