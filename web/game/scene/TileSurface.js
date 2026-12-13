import { TILE_FACES } from "../../rs/scene/SceneTileModel.js";

export const MAX_LEVELS = 4;
export const HEIGHT_MAP_LAYERS = MAX_LEVELS * 2;

export const TILE_SURFACE_NONE = 0;
export const TILE_SURFACE_PLAIN = 1;
export const TILE_SURFACE_SHAPED = 2;

export function getTileSurfaceKind(shape, rotation, hasUnderlay, hasOverlay) {
    const modelShape = shape + 1;
    const hasFaces = TILE_FACES[modelShape][rotation].some(face => face.overlay ? hasOverlay : hasUnderlay);
    if (!hasFaces) return TILE_SURFACE_NONE;
    return modelShape <= 2 ? TILE_SURFACE_PLAIN : TILE_SURFACE_SHAPED;
}
