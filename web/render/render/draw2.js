export function getMapZoneDistanceFromPoint([mapX, mapZ], tileX, tileZ) {
    const x = (tileX >> 3) - (mapX << 3);
    const z = (tileZ >> 3) - (mapZ << 3);
    return Math.max(0, -x, x - 7, -z, z - 7);
}

export function isMapWithinRenderDistance(square, tileX, tileZ, renderDistanceTiles) {
    return getMapZoneDistanceFromPoint(square, tileX, tileZ) <= Math.max(0, Math.ceil(renderDistanceTiles / 8));
}
