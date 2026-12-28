// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
import { CollisionFlag } from "../../common/CollisionFlag.js";

export function getCollisionFlagAt(meshes, level, tileX, tileY) {
    const key = `${tileX >> 6},${tileY >> 6}`;
    const map = meshes.get("instance") ?? meshes.get(key);
    // TSPS render/render/collision.ts: use the currently installed square,
    // even while replacement loc geometry is being prepared. Only a missing
    // square (or collision map) is unavailable to the local route finder.
    if (typeof map?.getCollisionFlag !== "function") return CollisionFlag.OBJECT_ROUTE_BLOCKER;
    const x = tileX - map.getRenderBaseTileX();
    const y = tileY - map.getRenderBaseTileY();
    const span = map.getLocalTileSpan();
    if (x < 0 || y < 0 || x >= span || y >= span) return CollisionFlag.OBJECT_ROUTE_BLOCKER;
    return map.getCollisionFlag(level, x, y) ?? CollisionFlag.OBJECT_ROUTE_BLOCKER;
}

export function getLocIdsAtTileAllLevels(host, tileX, tileY) {
    const map = host.mapManager?.getMapForWorldTile(tileX, tileY);
    if (!map) return [];
    const x = tileX - map.getRenderBaseTileX(), y = tileY - map.getRenderBaseTileY();
    const out = [];
    for (let level = 0; level < 4; level++) {
        const ids = map.getLocIdsAtLocal(level, x, y);
        const typeRots = map.getLocTypeRotsAtLocal(level, x, y);
        // Both arrays are scratch space reused on the next level.
        for (let i = 0; i < ids.length; i++) out.push({id: ids[i], level, typeRot: typeRots[i]});
    }
    return out;
}
