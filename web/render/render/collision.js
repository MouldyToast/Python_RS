// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
import { CollisionFlag } from "../../common/CollisionFlag.js";

export function getCollisionFlagAt(host, meshes, level, tileX, tileY) {
    const key = `${tileX >> 6},${tileY >> 6}`;
    const map = meshes.get(key);
    // The movement sync can fall back to the confirmed turn while a loc
    // generation is still being built or a map square has yet to publish.
    if (!map || map.reloadVersion !== host.locReloadVersions?.get(key)) return undefined;
    const x = tileX - map.getRenderBaseTileX();
    const y = tileY - map.getRenderBaseTileY();
    const span = map.getLocalTileSpan();
    if (x < 0 || y < 0 || x >= span || y >= span) return CollisionFlag.OBJECT_ROUTE_BLOCKER;
    return map.getCollisionFlag(level, x, y);
}
