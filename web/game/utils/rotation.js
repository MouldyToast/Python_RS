export function computeFacingRotation(dx, dy) {
    dx |= 0;
    dy |= 0;
    if (dx * dx + dy * dy < 16) return undefined;
    return Math.trunc(Math.atan2(dx, dy) * (1024 / Math.PI)) & 2047;
}

export function npcAddedRotation(rotationSpeed, angle) {
    return rotationSpeed === 0 ? 0 : angle & 2047;
}
