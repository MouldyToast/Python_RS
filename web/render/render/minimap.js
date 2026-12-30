import { getMapPlaneId } from "../../rs/map/MapFileIndex.js";
import { getMinimapMaps } from "../../widgets/gl/MinimapRenderer.js";

export function clearMinimapIconsForMap(host, mapX, mapY) {
    for (let level = 0; level < 4; level++) {
        host.minimapIcons.delete(getMapPlaneId(mapX, mapY, level));
    }
}

// A partial update can replace icons without supplying a new terrain grid.
export function registerMinimapData(host, square, mapData) {
    const client = host.osrsClient;
    const mapX = square.x >> 6, mapY = square.z >> 6;
    for (let level = 0; level < 4; level++) {
        const terrain = mapData.minimapTerrain?.[level];
        const layer = mapData.minimapLayers?.[level];
        if (terrain && mapData.minimapPalette[level] === client.brightness) {
            client.setMinimapFloor(mapX, mapY, terrain, level, layer);
        } else if (!terrain && layer) {
            client.updateMinimapLayer(mapX, mapY, level, layer);
        }
        const icons = mapData.minimapIcons?.[level];
        if (icons === undefined) continue;
        const key = getMapPlaneId(mapX, mapY, level);
        if (icons.length) host.minimapIcons.set(key, icons);
        else host.minimapIcons.delete(key);
    }
}

export function publishMinimapView(renderer, squares, position, level, angle, players, npcs, now, instanceMap, local, placements) {
    const client = renderer.osrsClient;
    if (!client) return;
    const x = position.x + 0.5, z = position.z + 0.5;
    const maps = getMinimapMaps(squares, x, z, instanceMap);
    const hidden = Boolean(local.hidden);
    renderer.minimapView = {x, z, level, angle, hidden, maps, instanceMap, players, npcs, local, now, placements,
        playerFraction: local.renderState?.fraction};
    client.onMinimapRender?.("frame");
}
