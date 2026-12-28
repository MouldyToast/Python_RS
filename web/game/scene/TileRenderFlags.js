import { clampPlane } from "../utils/PlaneUtil.js";

export const TILE_FLAG_UNDER_ROOF = 0x4;
export const TILE_FLAG_BRIDGE = 0x2;
export const TILE_FLAG_VIS_BELOW = 0x8;

// RuneLite SceneUploader tests the original map plane, even in a linked column.
// Only the draw group changes. Heights and interaction levels remain independent.
export function tileDrawPlane(mapLevel, bridgeFlags, sourceFlags) {
    if (sourceFlags & TILE_FLAG_VIS_BELOW) return 0;
    return mapLevel > 0 && (bridgeFlags & TILE_FLAG_BRIDGE) ? mapLevel - 1 : mapLevel;
}

export function getTileRenderFlagLocal(map, level, localTileX, localTileY) {
    return map?.getTileRenderFlag?.(level | 0, localTileX | 0, localTileY | 0) | 0;
}

export function isBridgeSurfaceLocal(map, level, localTileX, localTileY) {
    return !!map?.isBridgeSurface?.(level | 0, localTileX | 0, localTileY | 0);
}

export function hasBridgeColumnLocal(map, localTileX, localTileY) {
    return (getTileRenderFlagLocal(map, 1, localTileX, localTileY) & TILE_FLAG_BRIDGE) !== 0;
}

export function getTileRenderFlagAt(mapManager, level, tileX, tileY) {
    const map = mapManager.getMapForWorldTile(tileX, tileY);
    if (!map) return 0;
    return getTileRenderFlagLocal(map, clampPlane(level),
        tileX - map.getRenderBaseTileX(), tileY - map.getRenderBaseTileY());
}
