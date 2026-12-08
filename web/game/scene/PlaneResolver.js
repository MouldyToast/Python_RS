import { clampPlane } from "../utils/PlaneUtil.js";
import { TILE_FLAG_BRIDGE, hasBridgeColumnLocal, isBridgeSurfaceLocal } from "./TileRenderFlags.js";

export function resolveHeightSamplePlaneForLocal(square, plane, x, z) {
    plane = clampPlane(plane);
    const flags = square?.getTileRenderFlag?.(1, x, z) ?? square?.planes?.[1]?.renderFlags?.[x * 64 + z];
    return plane < 3 && (flags & TILE_FLAG_BRIDGE) ? plane + 1 : plane;
}

export function resolveInteractionPlaneForLocal(map, basePlane, localTileX, localTileY) {
    const plane = clampPlane(basePlane);
    if (isBridgeSurfaceLocal(map, plane, localTileX, localTileY)) return plane;
    if (plane === 0 && hasBridgeColumnLocal(map, localTileX, localTileY)) return 1;
    return plane;
}
