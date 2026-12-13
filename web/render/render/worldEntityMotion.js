// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
const FINE_UNITS_PER_TILE = 128;

export function getWorldEntityMovement(view, entity, type) {
    if (!entity?.hasPosition) return;
    const {x, z, orientation} = entity.position;
    const angle = (orientation & 2047) * Math.PI / 1024;
    return {
        x: x / FINE_UNITS_PER_TILE, z: z / FINE_UNITS_PER_TILE,
        centreX: view.baseX + view.sizeX / 2 + (type?.baseXOffset ?? 0) / FINE_UNITS_PER_TILE,
        centreZ: view.baseY + view.sizeY / 2 + (type?.baseYOffset ?? 0) / FINE_UNITS_PER_TILE,
        cos: Math.cos(angle), sin: Math.sin(angle),
    };
}

export function updateWorldEntityMotion(host) {
    const worldViews = host.osrsClient.worldViewManager;
    for (const [id, view] of worldViews.worldViews) {
        const entity = worldViews.getWorldEntity(id);
        const type = host.worldEntityOverlays.get(id)?.type;
        host.worldEntityAnimator.setMovement(id, getWorldEntityMovement(view, entity, type));
    }
}

export function projectDeckToWorld(host, id, fineX, fineZ) {
    const m = host.worldEntityAnimator.getMovement(id);
    if (!m) return;
    const x = fineX - m.centreX * FINE_UNITS_PER_TILE;
    const z = fineZ - m.centreZ * FINE_UNITS_PER_TILE;
    return {x: m.x * FINE_UNITS_PER_TILE + x * m.cos + z * m.sin,
        z: m.z * FINE_UNITS_PER_TILE + z * m.cos - x * m.sin};
}
