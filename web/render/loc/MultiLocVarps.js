// Adapted from TSPS MultiLocVarps. See web/runelite/LICENSE-TSPS.
import { isDoorLocType } from "./SceneLocs.js";

const varpsBySquare = new WeakMap();

export function multiLocVarps(tileLocIds, locTypeLoader, varbitLoader) {
    if (!tileLocIds) return new Map();
    const cached = varpsBySquare.get(tileLocIds);
    if (cached) return cached;
    const varps = new Map();
    const seen = new Set();
    for (const ids of tileLocIds) {
        for (const id of ids ?? []) {
            if (seen.has(id)) continue;
            seen.add(id);
            const type = locTypeLoader.load(id);
            if (!type?.transforms) continue;
            const varp = type.transformVarbit !== -1
                ? varbitLoader.load(type.transformVarbit)?.baseVar : type.transformVarp;
            if (varp === undefined || varp === -1 || varps.get(varp) === "full") continue;
            const door = type.transforms.some(variantId => {
                const variant = variantId >= 0 && locTypeLoader.load(variantId);
                return variant && isDoorLocType(variant);
            });
            varps.set(varp, door ? "full" : "loc");
        }
    }
    varpsBySquare.set(tileLocIds, varps);
    return varps;
}

export function multiLocVariants(tileLocIds, locTypeLoader, varManager) {
    const seen = new Set();
    const parts = [];
    for (const ids of tileLocIds ?? []) {
        for (const id of ids ?? []) {
            if (seen.has(id)) continue;
            seen.add(id);
            const type = locTypeLoader.load(id);
            if (type?.transforms) parts.push(`${id}:${type.transform(varManager, locTypeLoader)?.id ?? -1}`);
        }
    }
    return parts.join(",");
}
