// Per-square icon projection and deduplication from TSPS WorldMapTileIcons.
import { unpackWorldMapCoord } from "../../rs/map/WorldMapArea.js";

export function getWorldMapIcons(worldMap, mapX, mapY, level) {
    const state = worldMap.worldMapState;
    const area = state.currentArea;
    const key = `${area.id}:${mapX}:${mapY}:${level}`;
    const cached = worldMap.worldMapIconCache.get(key);
    if (cached) return cached;

    const icons = [];
    const seen = new Set();
    for (const icon of state.getIconsForTile(mapX, mapY, level)) {
        const source = unpackWorldMapCoord(icon.coord);
        const display = unpackWorldMapCoord(icon.displayCoord ?? icon.coord);
        const localX = display.x - mapX * 64, localY = display.y - mapY * 64;
        if (localX < 0 || localY < 0 || localX >= 64 || localY >= 64) continue;
        const position = icon.displayCoord === undefined ? area.position(source.plane, source.x, source.y) : display;
        if (!position) continue;
        const id = `${icon.element}:${localX}:${localY}`;
        if (seen.has(id)) continue;
        seen.add(id);
        const element = worldMap.mapElementTypeLoader?.load(icon.element);
        icons.push({
            elementId: icon.element,
            category: element?.category ?? icon.category,
            spriteId: element?.spriteId ?? icon.spriteId,
            worldMapVisible: element?.worldMapVisible,
            name: element?.name,
            textColor: element?.textColor,
            textSize: element?.textSize,
            horizontalAlignment: element?.horizontalAlignment,
            verticalAlignment: element?.verticalAlignment,
            displayX: position.x,
            displayY: position.y,
        });
    }
    // Bound the derived cache even for squares whose raster is missing.
    if (worldMap.worldMapIconCache.size >= 512) worldMap.worldMapIconCache.delete(worldMap.worldMapIconCache.keys().next().value);
    worldMap.worldMapIconCache.set(key, icons);
    return icons;
}
