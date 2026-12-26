import { isInSceneLocBorder } from "../../rs/scene/SceneNormals.js";
import { isDoorLoc } from "../loc/SceneLocs.js";
import { scheduleLocReload } from "./locs2.js";

// The renderer owns the dynamic placements and the cache slots they suppress.
export function locKey(x, y, level, shape) {
    return `${x},${y},${level},${shape}`;
}

export function onLocAddChange(host, locId, tile, level, shape, rotation) {
    const {x, y} = tile;
    const key = locKey(x, y, level, shape);
    const existing = host.addedLocs.get(key);
    if (existing?.locId === locId && existing.rotation === rotation) return;

    const animation = clearLocAnimation(host, x, y, level, shape, existing?.rotation ?? rotation);
    const replacedRotations = Array.from(new Set([...(existing?.replacedRotations ?? []), rotation]));
    host.addedLocs.set(key, {x, y, level, shape, rotation, locId, replacedRotations});
    const group = locGeometryGroup(host, locId);
    const removedGroup = existing && locGeometryGroup(host, existing.locId);
    scheduleLocGeometryUpdate(host, x, y, animation?.geometryGroup === "full" ||
        (removedGroup && removedGroup !== group) ? "full" : group);
}

export function locGeometryGroup(host, id) {
    const loader = host.osrsClient?.locTypeLoader;
    const type = id === undefined ? undefined : loader?.load(id);
    return type ? (isDoorLoc(type, host.osrsClient.varManager, loader) ? "door" : "loc") : "full";
}

export function scheduleLocGeometryUpdate(host, x, y, group) {
    const key = `${x >> 6},${y >> 6}`;
    const from = host.locMapRevisions.get(key) ?? 0;
    const to = ++host.locRevision;
    host.locMapRevisions.set(key, to);
    // Leave the whole six-tile source border to normal streaming and batch validation.
    const interior = (x & 63) >= 6 && (x & 63) < 58 && (y & 63) >= 6 && (y & 63) < 58;
    scheduleLocReload(host, x, y, group, interior ? {from, to} : undefined);
    const maps = host.mapManager;
    if (!maps || host.osrsClient?.manifest?.source !== "cache" || host.osrsClient.clientState?.inInstance) return;
    for (let mx = (x >> 6) - 1; mx <= (x >> 6) + 1; mx++) {
        for (let mz = (y >> 6) - 1; mz <= (y >> 6) + 1; mz++) {
            const key = `${mx},${mz}`;
            if (isInSceneLocBorder(x - mx * 64, y - mz * 64) &&
                (maps.gridMapIdSet.has(key) || maps.terrain.has(key))) {
                scheduleLocReload(host, mx * 64, mz * 64, "loc");
            }
        }
    }
}

export function getLocUpdates(host, mapX, mapY) {
    const within = ({x, y}) => mapX === undefined || (x >> 6) === mapX && (y >> 6) === mapY;
    return {
        extraLocs: [...host.addedLocs.values()].filter(within),
        locOverrides: [...host.locOverrides.values()].filter(within),
        locAnimationOverrides: [...host.locAnimationOverrides.values()].filter(within),
    };
}

// Called only after installing the matching square revision. Preserve any
// replacement or unknown slot until a later complete build proves it absent.
export function retireUnmatchedRemovals(host, removals) {
    for (const {x, y, level, shape, rotation, locId} of removals ?? []) {
        const key = `${locKey(x, y, level, shape)},${rotation},${locId}`;
        if (host.locOverrides.delete(key)) globalThis.sceneProbe?.count("edit.retired");
    }
}

export function clearLocAnimation(host, x, y, level, shape, rotation) {
    const key = `${locKey(x, y, level, shape)},${rotation}`;
    clearTimeout(host.locAnimTimers.get(key));
    host.locAnimTimers.delete(key);
    const override = host.locAnimationOverrides.get(key);
    host.locAnimationOverrides.delete(key);
    return override;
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
                scheduleLocReload(host, loc.x, loc.y, loc.geometryGroup);
            } else scheduleLocGeometryUpdate(host, loc.x, loc.y, locGeometryGroup(host, loc.locId));
        }
    }
}
