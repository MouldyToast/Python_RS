import { ModelData, renderMesh } from "../../model/ModelData.js";
import { getAppearance } from "./PlayerAppearance.js";
import palettes from "./PlayerDesignColors.json" with {type: "json"};

// PlayerComposition recolours the merged kit and equipment model before lighting.
export function applyBodyColors(model, colors) {
    function recolor(from, to) {
        model.recolor(from & 0xffff, to & 0xffff);
    }
    for (let part = 0; part < 5; part++) {
        const index = colors[part] ?? 0;
        const primary = palettes.PLAYER_BODY_RECOLOR_TO_1[part][index];
        const secondary = palettes.PLAYER_BODY_RECOLOR_TO_2[part][index];
        if (primary !== undefined) recolor(palettes.PLAYER_BODY_RECOLOR_FROM_1[part], primary);
        if (secondary !== undefined) recolor(palettes.PLAYER_BODY_RECOLOR_FROM_2[part], secondary);
    }
}

// Same twelve slots as player_masks._write_equipment, including bare arms, hair and jaw.
const kitPartBySlot = [-1, -1, -1, -1, 2, -1, 3, 5, 0, 4, 6, 1];

function mergePlayerModels(models) {
    // eb.ck keeps the first XYZ owner's skin and weights. Missing labels in
    // allocated Java arrays are zero. Leave absent face groups unallocated.
    const hasFaceSkins = models.some(model => model.faceSkins);
    for (const model of models) {
        model.vertexSkins ??= new Int32Array(model.verticesCount);
        if (hasFaceSkins) model.faceSkins ??= new Int32Array(model.faceCount);
    }
    return ModelData.merge(models, models.length);
}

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

// Ordinary poses still use equipment layers. They never determine merge order.
function renderLayers(model, slot, layer) {
    const priorities = model.faceRenderPriorities;
    const layers = new Uint8Array(model.faceCount);
    if (priorities && (slot === 1 || slot === 4)) {
        const bands = slot === 1 ? capeLayerByPriority(priorities) : bodyLayers(priorities);
        return layers.map((_, i) => bands.get(priorities[i]) ?? 0);
    }
    return layers.fill(layer);
}

function applyRenderLayers(mesh, parts, faceCount) {
    mesh.faceRenderLayers = new Uint8Array(faceCount);
    let offset = 0;
    // Worn layers and decals are relative to each source model. Torso kits
    // share a single priority range across their constituent models.
    for (const {model, sources, slot, layer} of parts) {
        for (const source of sources ?? [model]) {
            mesh.faceRenderLayers.set(renderLayers(source, slot, layer), offset);
            const priorities = source.faceRenderPriorities;
            if (sources && layer === 7 && slot !== 1 && priorities) {
                const ordered = [...new Set(priorities)].sort((a, b) => a - b);
                if (ordered.length > 1) {
                    mesh.faceDecalRanks ??= new Uint8Array(faceCount);
                    const ranks = new Map(ordered.map((p, rank) => [p, Math.min(rank, 3)]));
                    for (let f = 0; f < source.faceCount; f++) {
                        mesh.faceDecalRanks[offset + f] = ranks.get(priorities[f]);
                    }
                }
            }
            offset += source.faceCount;
        }
    }
}

export class PlayerModelLoader {
    constructor(idkTypeLoader, modelLoader, objTypeLoader) {
        this.idkTypeLoader = idkTypeLoader;
        this.modelLoader = modelLoader;
        this.objTypeLoader = objTypeLoader;
    }

    async loadPart(ids) {
        const models = await Promise.all(ids.map(async id => {
            const model = await this.modelLoader.getModel(id);
            if (!model) throw new Error("Missing player model " + id);
            return model;
        }));
        return {model: models.length === 1 ? models[0] : mergePlayerModels(models), sources: models};
    }

    async kitPart(id, slot) {
        const kit = await this.idkTypeLoader.load(id);
        if (!kit?.modelIds.length) return;
        const {model} = await this.loadPart(kit.modelIds);
        for (const [from, to] of kit.recolors) model.recolor(from, to);
        for (const [from, to] of kit.retextures) model.retexture(from, to);
        return {model, slot, layer: slot === 4 ? 3 : slot === 7 || slot === 10 ? 0 : 7};
    }

    async wornPart(obj, slot, gender) {
        const [primary, second, third] = gender ? [obj.femaleModel, obj.femaleModel1, obj.femaleModel2]
            : [obj.maleModel, obj.maleModel1, obj.maleModel2];
        if (!(primary >= 0)) return;
        const ids = [primary];
        if (second >= 0) {
            ids.push(second);
            if (third >= 0) ids.push(third);
        }
        // rev243 or.ab translates the assembled wearable, independently of inventory scale.
        const {model, sources} = await this.loadPart(ids);
        const offset = gender ? obj.femaleOffset : obj.maleOffset;
        if (offset) model.translate(0, offset, 0);
        for (const [i, from] of (obj.recolorFrom ?? []).entries()) model.recolor(from, obj.recolorTo[i]);
        for (const [i, from] of (obj.retextureFrom ?? []).entries()) model.retexture(from, obj.retextureTo[i]);
        return {model, sources, slot, layer: [4, 7, 10].includes(slot) ? 0 : slot === 2 ? 5 : 7};
    }

    async buildStaticModelFromEquipment(key) {
        const split = key.indexOf("~");
        const equipment = split < 0 ? key : key.slice(0, split);
        const {gender, kits, colors, equip} = getAppearance({
            equipment: equipment === "default" ? undefined : equipment,
            design: split < 0 ? undefined : key.slice(split + 1),
        });
        const objects = await Promise.all(kitPartBySlot.map((_, slot) =>
            equip[slot] >= 0 ? this.objTypeLoader.load(equip[slot]) : undefined));
        const hidden = new Set();
        for (const obj of objects) {
            if (!obj) continue;
            hidden.add(obj.wearPos2);
            hidden.add(obj.wearPos3);
        }
        // ld.au visits resolved slots in order, including sequence hand overrides.
        // Promise.all preserves that order even when cache requests finish out of order.
        const slots = await Promise.all(kitPartBySlot.map((part, slot) => {
            if (objects[slot]) return this.wornPart(objects[slot], slot, gender);
            if (!hidden.has(slot) && kits[part] >= 0) return this.kitPart(kits[part], slot);
        }));
        const parts = slots.filter(Boolean);
        const merged = mergePlayerModels(parts.map(part => part.model));
        applyBodyColors(merged, colors);
        const mesh = renderMesh(merged, true);
        if (!merged.faceRenderPriorities && merged.priority > 0) mesh.priority = merged.priority;
        applyRenderLayers(mesh, parts, merged.faceCount);
        return mesh;
    }
}
