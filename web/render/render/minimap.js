import { getMinimapMaps } from "../../widgets/gl/MinimapRenderer.js";

// Static images change on a full build. Partial loc updates only replace icons.
export function registerMinimapData(renderer, square, mapData) {
    if (mapData.minimapIcons) square.minimapIcons = mapData.minimapIcons;
    if (!mapData.minimapBlobs?.length) return;
    const client = renderer.osrsClient;
    for (let level = 0; level < 4; level++) {
        const blob = mapData.minimapPalette[level] === client.brightness && mapData.minimapBlobs[level];
        client.setMinimapImageUrl(square.x >> 6, square.z >> 6, blob ? URL.createObjectURL(blob) : undefined, level);
    }
}

export function publishMinimapView(renderer, squares, position, level, angle, players, npcEcs, now, instanceMap, local) {
    const client = renderer.osrsClient;
    if (!client) return;
    const x = position.x + 0.5, z = position.z + 0.5;
    const maps = getMinimapMaps(squares, x, z, instanceMap);
    const hidden = Boolean(local.hidden);
    renderer.minimapView = {x, z, level, angle, hidden, maps, instanceMap, players, npcEcs, local, now,
        playerFraction: local.renderState?.fraction};
    client.onMinimapRender?.();
}
