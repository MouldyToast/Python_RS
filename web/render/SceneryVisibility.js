// Python_RS vertices are centred on the square, 32 tiles from its SW corner.
export function sceneryBoundsVisible({min, max}, baseX, baseZ, playerX, playerZ, distance, inFrustum) {
    const x = playerX - baseX - 32;
    const z = playerZ - baseZ - 32;
    const near = Math.max(min[0] - x, x - max[0], min[2] - z, z - max[2], 0);
    return near <= distance && inFrustum({min, max});
}

export function useLodRange(range, map, point, lodDistance) {
    const x = map.x + range.chunk[0], z = map.z + range.chunk[1];
    const near = Math.max(x - point.x, point.x - x - 8, z - point.y, point.y - z - 8, 0);
    return near > lodDistance;
}

export function sceneryRangeVisible(range, map, point, distance, inFrustum) {
    return !range.bounds || sceneryBoundsVisible(range.bounds, map.x, map.z, point.x, point.y, distance, inFrustum);
}
