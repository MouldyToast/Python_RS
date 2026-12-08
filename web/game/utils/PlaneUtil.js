export function clampPlane(plane) {
    return Math.max(0, Math.min(3, plane | 0));
}
