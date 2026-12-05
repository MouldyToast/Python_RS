export function resolveHeightSamplePlaneForLocal(square, plane, x, z) {
    const flags = square?.planes[1]?.renderFlags?.[x * 64 + z];
    return plane < 3 && (flags & 2) ? plane + 1 : plane;
}
