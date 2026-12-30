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
        return models.length === 1 ? models[0] : mergePlayerModels(models);
    }

    async kitPart(id) {
        const kit = await this.idkTypeLoader.load(id);
        if (!kit?.modelIds.length) return;
        const model = await this.loadPart(kit.modelIds);
        for (const [from, to] of kit.recolors) model.recolor(from, to);
        for (const [from, to] of kit.retextures) model.retexture(from, to);
        return model;
    }

    async wornPart(obj, gender) {
        const [primary, second, third] = gender ? [obj.femaleModel, obj.femaleModel1, obj.femaleModel2]
            : [obj.maleModel, obj.maleModel1, obj.maleModel2];
        if (!(primary >= 0)) return;
        const ids = [primary];
        if (second >= 0) {
            ids.push(second);
            if (third >= 0) ids.push(third);
        }
        // rev243 or.ab translates the assembled wearable, independently of inventory scale.
        const model = await this.loadPart(ids);
        const offset = gender ? obj.femaleOffset : obj.maleOffset;
        if (offset) model.translate(0, offset, 0);
        for (const [i, from] of (obj.recolorFrom ?? []).entries()) model.recolor(from, obj.recolorTo[i]);
        for (const [i, from] of (obj.retextureFrom ?? []).entries()) model.retexture(from, obj.retextureTo[i]);
        return model;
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
            if (objects[slot]) return this.wornPart(objects[slot], gender);
            if (!hidden.has(slot) && kits[part] >= 0) return this.kitPart(kits[part]);
        }));
        const merged = mergePlayerModels(slots.filter(Boolean));
        applyBodyColors(merged, colors);
        const mesh = renderMesh(merged, true);
        if (!merged.faceRenderPriorities && merged.priority > 0) mesh.priority = merged.priority;
        return mesh;
    }
}
