import { getMapPlaneId } from "../../rs/map/MapFileIndex.js";
import { getMinimapMaps } from "../../widgets/gl/MinimapRenderer.js";

export function clearMinimapIconsForMap(host, mapX, mapY) {
    for (let level = 0; level < 4; level++) {
        host.minimapIcons.delete(getMapPlaneId(mapX, mapY, level));
    }
}

// A partial update can replace icons without supplying a new floor image.
export function registerMinimapData(host, square, mapData) {
    const client = host.osrsClient;
    const mapX = square.x >> 6, mapY = square.z >> 6;
    for (let level = 0; level < 4; level++) {
        const blob = mapData.minimapBlobs?.[level];
        const layer = mapData.minimapLayers?.[level];
        if (blob && mapData.minimapPalette[level] === client.brightness) {
            client.setMinimapImageUrl(mapX, mapY, URL.createObjectURL(blob), level, layer);
        } else if (!blob && layer) {
            client.updateMinimapLayer(mapX, mapY, level, layer);
        }
        const icons = mapData.minimapIcons?.[level];
        if (icons === undefined) continue;
        const key = getMapPlaneId(mapX, mapY, level);
        if (icons.length) host.minimapIcons.set(key, icons);
        else host.minimapIcons.delete(key);
    }
}

export function publishMinimapView(renderer, squares, position, level, angle, players, npcEcs, now, instanceMap, local) {
    const client = renderer.osrsClient;
    if (!client) return;
    // Snap the shared centre before rotation so scenery stays stable between source pixels.
    // The minimap texture has four pixels per tile regardless of display zoom.
    const x = Math.floor((position.x + 0.5) * 4) / 4;
    const z = Math.floor((position.z + 0.5) * 4) / 4;
    const maps = getMinimapMaps(squares, x, z, instanceMap);
    const hidden = Boolean(local.hidden);
    renderer.minimapView = {x, z, level, angle, hidden, maps, instanceMap, players, npcEcs, local, now,
        playerFraction: local.renderState?.fraction};
    client.onMinimapRender?.();
}
