// TSPS draw.ts places world graphics in the map that owns their tile.
export function getGfxPlacement({renderer, level, baseX, baseZ, groundY}, x, z, plane, height, worldViewId, halfSize = 0) {
    if (worldViewId === undefined && plane !== level) return;
    const deck = renderer.worldEntityOverlays.get(worldViewId);
    const transform = renderer.worldEntityAnimator.getTransform(worldViewId);
    if (worldViewId !== undefined && (!transform || renderer.interactionView?.placements?.get(worldViewId)?.hidden !== false ||
        !deck?.meshes?.has(`${x >> 6},${z >> 6}`))) return;
    return {worldViewId, transform: transform?.matrix,
        offset: [x - baseX - 31.5, groundY(x, z, halfSize, plane, deck) + height / 128, z - baseZ - 31.5]};
}
