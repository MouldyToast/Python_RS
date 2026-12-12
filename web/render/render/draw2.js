export function resolveEffectiveRenderDistanceTiles(host) {
    return Math.max(25, Math.min(90, host.osrsClient.renderDistance | 0));
}

export function getMapZoneDistanceFromPoint(map, tileX, tileZ) {
    const originX = map.baseWorldX ?? map.x ?? map[0] * 64;
    const originZ = map.baseWorldY ?? map.z ?? map[1] * 64;
    const x = (tileX >> 3) - (originX >> 3);
    const z = (tileZ >> 3) - (originZ >> 3);
    return Math.max(0, -x, x - 7, -z, z - 7);
}

export function isMapWithinRenderDistance(map, tileX, tileZ, renderDistanceTiles, renderDistancePadTiles = 0) {
    const zones = Math.max(0, Math.ceil((renderDistanceTiles + renderDistancePadTiles) / 8));
    return getMapZoneDistanceFromPoint(map, tileX, tileZ) <= zones;
}
