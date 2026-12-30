// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
const FINE_UNITS_PER_TILE = 128;

// Resolve after interpolation. A retained mesh or a recycled id cannot
// take over a camera target from a previous WORLDENTITY_INFO allocation.
export function sailingCameraTarget(client, worldViewId) {
    const target = client.clientState?.cameraTarget;
    if (target?.hasPosition && target.worldViewId === worldViewId &&
        client.worldViewManager.getWorldEntity(worldViewId) === target) return target.position;
}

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
    const views = host.osrsClient?.worldViewManager;
    const view = views?.getWorldView(id);
    const m = host.worldEntityAnimator.getMovement(id) ?? (view && getWorldEntityMovement(
        view, views.getWorldEntity(id), host.worldEntityOverlays.get(id)?.type));
    if (!m) return;
    const x = fineX - m.centreX * FINE_UNITS_PER_TILE;
    const z = fineZ - m.centreZ * FINE_UNITS_PER_TILE;
    return {x: m.x * FINE_UNITS_PER_TILE + x * m.cos + z * m.sin,
        z: m.z * FINE_UNITS_PER_TILE + z * m.cos - x * m.sin};
}

export function pickSeaPoint(host, id, ray) {
    const boat = host.osrsClient.worldViewManager.getWorldEntity(id);
    if (!boat?.hasPosition || Math.abs(ray.direction[1]) < 1e-5) return;
    const x = boat.position.x / FINE_UNITS_PER_TILE, z = boat.position.z / FINE_UNITS_PER_TILE;
    const square = host.mapManager?.getMapForWorldTile(x, z);
    if (!square) return;
    const y = host.sceneRaycaster.sampleHeightAtExactPlane(square, x, z, 0);
    const t = (y - ray.eye[1]) / ray.direction[1];
    if (!(t >= 0)) return;
    return {x: (ray.eye[0] + t * ray.direction[0]) * FINE_UNITS_PER_TILE,
        z: (ray.eye[2] + t * ray.direction[2]) * FINE_UNITS_PER_TILE};
}
