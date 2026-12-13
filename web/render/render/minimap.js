import { getMinimapMaps } from "../../widgets/gl/MinimapRenderer.js";

// The installed terrain square owns its worker-produced minimap resources.
export function registerMinimapData(square, mapData) {
    if (mapData.minimapBlobs) {
        square.minimapBlobs = mapData.minimapBlobs;
        square.minimapPalette = mapData.minimapPalette;
    }
    if (mapData.minimapIcons) square.minimapIcons = mapData.minimapIcons;
}

export function publishMinimapView(renderer, squares, position, level, angle, players, npcEcs, now, instanceMap, local) {
    const client = renderer.osrsClient;
    if (!client) return;
    const x = position.x + 0.5, z = position.z + 0.5;
    const maps = getMinimapMaps(squares, x, z, instanceMap);
    const hidden = Boolean(local.hidden);
    renderer.minimapView = {x, z, level, angle, hidden, maps, players, npcEcs, local, now,
        playerFraction: local.renderState?.fraction};
    client.onMinimapRender?.();
}
