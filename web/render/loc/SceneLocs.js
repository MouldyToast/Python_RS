import { TILE_FACES } from "../../rs/scene/SceneTileModel.js";
const doorNames = ["door", "gate", "trapdoor", "portcullis", "grill"];
const doorActions = new Set(["open", "close", "unlock", "lock"]);

export function isDoorLocType(locType) {
    if ((locType.seqId ?? -1) !== -1) return false;
    const name = locType.name?.toLowerCase() ?? "";
    return doorNames.some(word => name.includes(word)) ||
        !!locType.actions?.some(action => action && doorActions.has(action.toLowerCase()));
}

export function isDoorLoc(locType, varManager, loader) {
    const shown = locType.transforms && varManager ? locType.transform(varManager, loader) : locType;
    return shown !== undefined && isDoorLocType(shown);
}

export function isRoofLocModelType(modelType) {
    return modelType >= 12 && modelType <= 21;
}

export function getLocPlaneCullLevel(scene, originalLevel, x, z, modelType) {
    const tile = x * 64 + z;
    const levels = scene.planes;
    const bridge = !!(levels[1]?.renderFlags?.[tile] & 2);
    const level = bridge ? Math.max(0, originalLevel - 1) : originalLevel;
    const flags = levels[level]?.renderFlags?.[tile] ?? 0;
    const basePlaneCullLevel = flags & 8 ? 0 : bridge && level > 0 ? level - 1 : level;
    if (!isRoofLocModelType(modelType)) return basePlaneCullLevel;
    const baseTarget = level <= 1 ? level + 1 : level;
    return Math.max(basePlaneCullLevel, baseTarget, originalLevel);
}

export function isLowDetail(plane, x, z, type, shape) {
    const tile = x * 64 + z;
    if (shape === 22 && type.interactive === false && type.clipType !== 1 && !type.obstructsGround) {
        const [color, texture, overlayShape, rotation] = plane.overlays?.[tile] ?? [null, null, -1, 0];
        const underlay = plane.colors?.[tile] != null || plane.floorTextures?.[tile] != null;
        return TILE_FACES[overlayShape + 1][rotation].every(face =>
            face.overlay ? color != null || texture != null : underlay);
    }
    const decoration = shape >= 4 && shape <= 8;
    return !!(type.interactive && (shape === 10 || shape === 11 || decoration) &&
        (plane.renderFlags?.[tile] & 4));
}
