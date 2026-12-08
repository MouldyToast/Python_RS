// The renderer owns the dynamic placements and the cache slots they suppress.
export function locKey(x, y, level, shape) {
    return `${x},${y},${level},${shape}`;
}

export function onLocAddChange(host, locId, tile, level, shape, rotation) {
    const {x, y} = tile;
    const key = locKey(x, y, level, shape);
    const existing = host.addedLocs.get(key);
    if (existing?.locId === locId && existing.rotation === rotation) return;

    clearLocAnimation(host, x, y, level, shape, existing?.rotation ?? rotation);
    const replacedRotations = Array.from(new Set([...(existing?.replacedRotations ?? []), rotation]));
    host.addedLocs.set(key, {x, y, level, shape, rotation, locId, replacedRotations});
    scheduleLocGeometryUpdate(host, x, y);
}

export function scheduleLocGeometryUpdate(host, x, y) {
    host.locMapRevisions.set(`${x >> 6},${y >> 6}`, ++host.locRevision);
    scheduleLocRefresh(host);
}

export function scheduleLocRefresh(host) {
    if (host.locRefreshScheduled) return;
    host.locRefreshScheduled = true;
    queueMicrotask(() => {
        host.locRefreshScheduled = false;
        host.refreshLocGeometry?.();
    });
}

export function getLocUpdates(host, mapX, mapY) {
    const within = ({x, y}) => mapX === undefined || (x >> 6) === mapX && (y >> 6) === mapY;
    return {
        extraLocs: [...host.addedLocs.values()].filter(within),
        locOverrides: [...host.locOverrides.values()].filter(within),
        locAnimationOverrides: [...host.locAnimationOverrides.values()].filter(within),
    };
}

export function clearLocAnimation(host, x, y, level, shape, rotation) {
    const key = `${locKey(x, y, level, shape)},${rotation}`;
    clearTimeout(host.locAnimTimers.get(key));
    host.locAnimTimers.delete(key);
    host.locAnimationOverrides.delete(key);
}

export function clearLocUpdates(host, zone) {
    const within = ({x, y, level}) => !zone || (level === zone.level &&
        (x >> 3) === (zone.x >> 3) && (y >> 3) === (zone.y >> 3));
    for (const store of [host.addedLocs, host.locOverrides, host.locAnimationOverrides]) {
        for (const [key, loc] of store) {
            if (!within(loc)) continue;
            store.delete(key);
            if (store === host.locAnimationOverrides) {
                clearTimeout(host.locAnimTimers.get(key));
                host.locAnimTimers.delete(key);
                scheduleLocRefresh(host);
            } else scheduleLocGeometryUpdate(host, loc.x, loc.y);
        }
    }
}
