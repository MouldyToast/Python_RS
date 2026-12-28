import { isMapWithinRenderDistance } from "../draw2.js";

export function isGeometryMapVisible(mapManager, map, cullTile, renderDistance) {
    return mapManager.worldEntityMapIds.has(map.id) ||
        isMapWithinRenderDistance(map, cullTile.x, cullTile.y, renderDistance, 0);
}
