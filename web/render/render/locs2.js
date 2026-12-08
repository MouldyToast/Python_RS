import { locKey, scheduleLocGeometryUpdate } from "./locs.js";

export function onLocDel(host, tile, level, shape, rotation) {
    const {x, y} = tile;
    const key = locKey(x, y, level, shape);
    const added = host.addedLocs.get(key);
    const map = host.mapManager?.getMapForWorldTile(x, y);
    let removedId;
    if (added?.rotation === rotation) removedId = added.locId;
    else if (map) {
        const localX = x - map.getRenderBaseTileX(), localY = y - map.getRenderBaseTileY();
        const ids = map.getLocIdsAtLocal(level, localX, localY);
        const typeRots = map.getLocTypeRotsAtLocal(level, localX, localY);
        const index = typeRots.indexOf(shape | (rotation << 6));
        if (index >= 0) removedId = ids[index];
    }
    const overrideKey = `${key},${rotation},${removedId ?? -1}`;
    if (!added && host.locOverrides.has(overrideKey)) return;
    host.addedLocs.delete(key);
    // Only hide the added loc's own static replay. Its replaced cache slots return.
    host.locOverrides.set(overrideKey, {x, y, level, shape, rotation, locId: removedId});
    scheduleLocGeometryUpdate(host, x, y);
}
