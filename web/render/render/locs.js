import { isInSceneLocBorder } from "../../rs/scene/SceneNormals.js";
import { isDoorLoc } from "../loc/SceneLocs.js";
import { matchingLocSlotIds, shapeSlotOverride } from "../loc/LocSlots.js";
import { getLocIdsAtTileAllLevels } from "./collision.js";
import { scheduleLocReload } from "./locs2.js";

// The renderer owns the dynamic placements and the cache slots they suppress.
export function locKey(x, y, level, shape) {
    return `${x},${y},${level},${shape}`;
}

function addChangeSlotIds(host, tile, level, shape, rotation) {
    const locs = getLocIdsAtTileAllLevels(host, tile.x, tile.y).filter(loc => loc.level === level);
    return matchingLocSlotIds(locs.map(loc => loc.id), locs.map(loc => loc.typeRot), shape, rotation);
}

// Keep the cache ids displaced by the first add. The installed index may now
// contain only the server object, or may just have become available.
function reconcileAdded(host, added, tile, level, shape, rotation) {
    const recorded = new Set(added.replacedIds);
    const slot = locKey(tile.x, tile.y, level, shape);
    let changed = false;
    const {x, y} = tile;
    for (const id of recorded) {
        const key = `${slot},${id}`;
        if (host.locOverrides.has(key)) continue;
        host.locOverrides.set(key, {x, y, level, shape, rotation, locId: id});
        changed = true;
    }
    for (const id of addChangeSlotIds(host, tile, level, shape, rotation)) {
        if (id === added.locId || recorded.has(id)) continue;
        // An explicit server deletion must survive removal of the replacement.
        if (shapeSlotOverride(host.locOverrides, x, y, level, shape, rotation, id)) continue;
        const key = `${slot},${id}`;
        host.locOverrides.set(key, {x, y, level, shape, rotation, locId: id});
        recorded.add(id);
        changed = true;
    }
    if (changed) added.replacedIds = [...recorded];
    return changed;
}

export function onLocAddChange(host, locId, tile, level, shape, rotation) {
    const {x, y} = tile;
    const key = locKey(x, y, level, shape);
    const existing = host.addedLocs.get(key);
    // Instance and deck templates are suppressed by shape in the scene builder.
    const instance = host.osrsClient?.clientState?.inInstance;
    if (existing?.locId === locId && existing.rotation === rotation) {
        if (!instance && reconcileAdded(host, existing, tile, level, shape, rotation)) {
            placementChanged(host, x, y, locGeometryGroup(host, locId));
        }
        return;
    }

    const animation = clearLocAnimation(host, x, y, level, shape, existing?.rotation ?? rotation);
    // A displacement belongs to the added object. Explicit native deletes
    // retain their rotation and survive when this object's overrides go away.
    const derived = instance ? [] : addChangeSlotIds(host, tile, level, shape, rotation)
        .filter(id => !shapeSlotOverride(host.locOverrides, x, y, level, shape, rotation, id));
    const replacedIds = [...new Set([...(existing?.replacedIds ?? []), ...derived])];
    host.addedLocs.set(key, {x, y, level, shape, rotation, locId, replacedIds});
    for (const id of replacedIds) {
        const overrideKey = `${key},${id}`;
        if (!host.locOverrides.has(overrideKey)) {
            host.locOverrides.set(overrideKey, {x, y, level, shape, rotation, locId: id});
        }
    }
    const group = locGeometryGroup(host, locId);
    const removedGroup = existing && locGeometryGroup(host, existing.locId);
    placementChanged(host, x, y, animation?.geometryGroup === "full" ||
        (removedGroup && removedGroup !== group) ? "full" : group);
}

export function locGeometryGroup(host, id) {
    const loader = host.osrsClient?.locTypeLoader;
    const type = id === undefined ? undefined : loader?.load(id);
    return type ? (isDoorLoc(type, host.osrsClient.varManager, loader) ? "door" : "loc") : "full";
}

export function locUpdateGroup(host, key) {
    if (host.pendingLocUpdates?.has(key)) return "full";
    if (host.pendingDoorLocUpdates?.has(key)) return "door";
    if (host.pendingLocGeometryUpdates?.has(key)) return "loc";
}

export function clearLocGroup(host, key) {
    host.pendingDoorLocUpdates?.delete(key);
    host.pendingLocGeometryUpdates?.delete(key);
    host.pendingLocUpdates?.delete(key);
}

export function scheduleLocGeometryUpdate(host, mapX, mapY, group) {
    const key = `${mapX},${mapY}`;
    const request = {group};
    if (globalThis.sceneProbe) {
        const prior = host.pendingLocReloadMaps?.get(key) ?? host.activeLocReloads?.get(key);
        request.groups = (prior?.groups ?? 0) | (group === "door" ? 1 : group === "loc" ? 2 : 0);
    }
    const previous = locUpdateGroup(host, key);
    if (previous && previous !== group) group = "full";
    if (group === "door") (host.pendingDoorLocUpdates ??= new Set()).add(key);
    else if (group === "loc") (host.pendingLocGeometryUpdates ??= new Set()).add(key);
    else {
        host.pendingDoorLocUpdates?.delete(key);
        host.pendingLocGeometryUpdates?.delete(key);
        (host.pendingLocUpdates ??= new Set()).add(key);
    }
    request.group = group;
    scheduleLocReload(host, mapX, mapY, request);
}

// Only placement changes invalidate the native tile revision and border lighting.
export function placementChanged(host, x, y, group) {
    host.locMapRevisions.set(`${x >> 6},${y >> 6}`, ++host.locRevision);
    scheduleLocGeometryUpdate(host, x >> 6, y >> 6, group);
    const maps = host.mapManager;
    if (!maps || host.osrsClient?.manifest?.source !== "cache" || host.osrsClient.clientState?.inInstance) return;
    for (let mx = (x >> 6) - 1; mx <= (x >> 6) + 1; mx++) {
        for (let mz = (y >> 6) - 1; mz <= (y >> 6) + 1; mz++) {
            const key = `${mx},${mz}`;
            if (isInSceneLocBorder(x - mx * 64, y - mz * 64) &&
                (maps.gridMapIdSet.has(key) || maps.terrain.has(key))) {
                scheduleLocGeometryUpdate(host, mx, mz, "loc");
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
                scheduleLocGeometryUpdate(host, loc.x >> 6, loc.y >> 6, loc.geometryGroup);
            } else placementChanged(host, loc.x, loc.y, locGeometryGroup(host, loc.locId));
        }
    }
}
