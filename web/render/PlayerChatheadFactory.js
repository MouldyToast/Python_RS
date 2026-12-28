// Adapted from TSPS 336722dc. See web/LICENSE-cache-model-reader.
import { ModelData } from "../rs/model/ModelData.js";
import { applyBodyColors } from "../rs/config/player/PlayerModelLoader.js";
import { ChatheadFactory } from "./ChatheadFactory.js";

export class PlayerChatheadFactory extends ChatheadFactory {
    constructor(modelLoader, textureLoader, idkLoader, objTypeLoader, requestRender) {
        super(modelLoader, textureLoader, requestRender);
        this.idkLoader = idkLoader;
        this.objTypeLoader = objTypeLoader;
    }

    get(appearance) {
        if (appearance) return this.cached(JSON.stringify(appearance), appearance);
    }

    async defaultKits(gender) {
        // Body type B defaults to the clean-shaven jaw in PlayerAppearance.defaultFemale.
        const defaults = [-1, gender === 1 ? 296 : -1], fallback = [-1, -1];
        for (const id of await this.idkLoader.ids()) {
            const kit = await this.idkLoader.load(id);
            const part = kit.bodyPartyId - gender * 7;
            if (part !== 0 && part !== 1) continue;
            if (fallback[part] < 0) fallback[part] = id;
            if (!kit.nonSelectable && defaults[part] < 0) defaults[part] = id;
            if (!defaults.includes(-1)) break;
        }
        return defaults.map((id, i) => id < 0 ? fallback[i] : id);
    }

    async headItem(raw) {
        // Native item IDs precede legacy encodings. Prefer a definition with head models.
        const candidates = new Set([raw]);
        for (const offset of [0, -512, -1024, -2048, 512, 1024, 2048]) {
            const id = (raw & 0x7fff) + offset;
            if (id >= 0) candidates.add(id);
        }
        let item;
        for (const id of candidates) {
            const obj = await this.objTypeLoader.load(id);
            if (!obj?.name || obj.name === "null") continue;
            item ??= obj;
            if ([obj.maleHeadModel, obj.maleHeadModel2, obj.femaleHeadModel, obj.femaleHeadModel2]
                .some(model => model >= 0)) {
                item = obj;
                break;
            }
        }
        if (item?.noteTemplate >= 0 && item.unnotedId >= 0) item = await this.objTypeLoader.load(item.unnotedId) ?? item;
        if (item?.placeholderTemplate >= 0 && item.placeholder >= 0) item = await this.objTypeLoader.load(item.placeholder) ?? item;
        return {item, candidates};
    }

    async build({gender, colors, kits, equip}) {
        if (kits?.length > 7) {
            if (!equip?.length || equip[0] === -1) equip = kits;
            kits = undefined;
        }
        let [hair = -1, jaw = -1] = kits ?? [];
        if (hair < 0 || jaw < 0) {
            const defaults = await this.defaultKits(gender);
            if (hair < 0) hair = defaults[0];
            if (jaw < 0) jaw = defaults[1];
        }
        const ids = [];
        const addKit = async id => {
            if (!(id >= 0)) return;
            const kit = await this.idkLoader.load(id);
            // Clean-shaven kits intentionally have no interface models.
            for (const mid of kit?.ifModelIds ?? []) {
                if (mid >= 0) ids.push({id: mid});
            }
        };
        const head = equip?.[0];
        if (head >= 256 && head < 512) {
            hair = head - 256;
        } else if (head >= 0) {
            const {item, candidates} = await this.headItem(head);
            if (item) {
                const prefix = gender === 1 ? "female" : "male";
                let models = [item[prefix + "HeadModel"], item[prefix + "HeadModel2"]].filter(id => id >= 0);
                if (models.length) {
                    const covered = [item.wearPos2, item.wearPos3];
                    if (covered.includes(8)) hair = -1;
                    if (covered.includes(11)) jaw = -1;
                } else {
                    models = ["Model", "Model1", "Model2"].map(suffix => item[prefix + suffix]).filter(id => id >= 0);
                    if (models.length) hair = -1;
                }
                for (const id of models) ids.push({id, item});
            } else {
                for (const id of candidates) {
                    const part = await this.modelLoader.getModel(id);
                    if (part) {
                        ids.push({part});
                        hair = -1;
                        break;
                    }
                }
            }
        }
        await addKit(hair);
        await addKit(jaw);
        if (!ids.length) return;
        const models = await Promise.all(ids.map(async ({id, item, part}) => {
            const data = part ?? await this.modelLoader.getModel(id);
            if (!data || !item) return data;
            for (const [i, from] of (item.recolorFrom ?? []).entries()) data.recolor(from, item.recolorTo[i]);
            for (const [i, from] of (item.retextureFrom ?? []).entries()) data.retexture(from, item.retextureTo[i]);
            return data;
        }));
        if (models.some(model => !model)) throw new Error("Incomplete player portrait");
        const merged = ModelData.merge(models, models.length);
        applyBodyColors(merged, colors ?? []);
        return merged.light(128, 850, -30, -50, -30);
    }
}
