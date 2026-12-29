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
    // The low two bits preserve the existing actor grounding categories.
    // df.an also needs the triangle layout after the worker drops overlays.
    // eu uses paint for 0 and 1. Model 2 has a rotating diagonal (fy).
    if (modelShape < 2) return TILE_SURFACE_PLAIN;
    const kind = modelShape === 2 ? TILE_SURFACE_PLAIN : TILE_SURFACE_SHAPED;
    return kind | (rotation << 2) | (modelShape << 4);
}

export function tileSurfaceFaces(surface) {
    if (surface === TILE_SURFACE_NONE) return;
    return TILE_FACES[surface >> 4][(surface >> 2) & 3];
}
