// Adapted from TSPS SceneryPolicy. See web/runelite/LICENSE-TSPS.
export function sceneryBuildOptions(client, mapX, mapY, margin = 0) {
    const settings = client.clientPlugins?.scenerySettings?.();
    if (!Number.isFinite(settings?.detailDistance) || client.clientState?.inInstance) return {farOnly: false};
    const player = client.renderer?.localPlayer ?? client.getPlayerPosition?.();
    if (!Number.isFinite(player?.x) || !Number.isFinite(player?.z) || player.onWorldEntity ||
        player.worldViewId >= 0 || client.worldRenderer?.getControlledPlayerWorldViewId?.() >= 0) return {farOnly: false};
    const {x, z} = player;
    const distance = Math.max(mapX * 64 - x, x - (mapX + 1) * 64,
        mapY * 64 - z, z - (mapY + 1) * 64, 0);
    return {farOnly: distance > Math.max(96, settings.detailDistance + 64) + margin};
}

const scans = new WeakMap();

export function syncSceneryDetail(renderer, now = performance.now()) {
    const manager = renderer.mapManager;
    if (!manager.completedSquares || manager.clientState?.inInstance || !manager.windowKey) return;
    let state = scans.get(manager);
    if (!state) {
        if (!manager.client.clientPlugins?.scenerySettings?.()) return;
        scans.set(manager, state = {next: 0, requested: new Map()});
    }
    if (now < state.next) return;
    state.next = now + 250;
    for (const key of state.requested.keys()) {
        if (!manager.terrain.has(key) || !manager.gridMapIdSet.has(key)) state.requested.delete(key);
    }

    // Two passes avoid sorting or allocating the resident list. Playable
    // promotions are already unconditional in the foreground admission path.
    for (const upgrade of [true, false]) {
        for (const square of manager.streamOrder) {
            const {key, mapId} = square;
            const mesh = manager.terrain.get(key);
            if (!mesh || !!mesh.farOnly !== upgrade || manager.worldEntityMapIds.has(mapId)) continue;
            if (!manager.visibleKeys.has(key) && !manager.canPreloadOffscreen()) continue;
            const far = manager.wantsFar(square);
            globalThis.sceneProbe?.detailTarget?.(mesh, far);
            if (far === !!mesh.farOnly) {
                state.requested.delete(key);
                continue;
            }
            if (far && !manager.wantsFar(square, 64)) continue;
            if (manager.loadingMapIds.has(key) || now - (state.requested.get(key) ?? -Infinity) < 10000) continue;
            if (manager.loadMap(square, false, false, true)) state.requested.set(key, now);
            return;
        }
    }
}
