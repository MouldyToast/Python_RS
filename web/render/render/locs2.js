import { LOC_RELOAD_FLUSH_DELAY_MS } from "./constants.js";
import { LocAnimated } from "../loc/LocAnimated.js";
import { preparedLocSequence } from "../../rs/scene/LocPacketAnimation.js";
import { shapeSlotOverride, suppressShapeSlotAt } from "../loc/LocSlots.js";
import { getLocIdsAtTileAllLevels } from "./collision.js";
import { discardStreamMap } from "./streaming.js";
import { clearLocGroup, clearLocAnimation, locGeometryGroup, locKey, placementChanged, scheduleLocGeometryUpdate } from "./locs.js";

export function onLocDel(host, tile, level, shape, rotation) {
    const {x, y} = tile;
    const key = locKey(x, y, level, shape);
    const added = host.addedLocs.get(key);
    const wasAdded = added?.rotation === rotation;
    const removedId = wasAdded ? added.locId : getLocIdsAtTileAllLevels(host, x, y)
        .find(loc => loc.level === level && loc.typeRot === (shape | rotation << 6))?.id;
    const animated = host.locAnimationOverrides.get(`${key},${rotation}`);
    if (!added && !animated && shapeSlotOverride(host.locOverrides, x, y, level, shape, rotation, removedId)) return;
    clearLocAnimation(host, x, y, level, shape, rotation);
    host.addedLocs.delete(key);
    suppressShapeSlotAt(host.locOverrides, x, y, level, shape, rotation, removedId);
    if (added) {
        // Remove only the displaced entries. The explicit deletion above
        // keeps a replay of the cache object itself hidden.
        for (const id of added.replacedIds) host.locOverrides.delete(`${key},${id}`);
    }
    placementChanged(host, x, y, animated?.geometryGroup === "full"
        ? "full" : locGeometryGroup(host, removedId));
}

export function onLocAnim(host, tile, level, shape, rotation, animId, receivedAt) {
    const {x, y} = tile;
    const slot = locKey(x, y, level, shape);
    const added = host.addedLocs.get(slot);
    const map = host.mapManager?.getMapForWorldTile(x, y);
    let locId = added?.rotation === rotation ? added.locId : undefined;
    if (locId === undefined && map) {
        const localX = x - map.getRenderBaseTileX(), localY = y - map.getRenderBaseTileY();
        const index = map.getLocTypeRotsAtLocal(level, localX, localY).indexOf(shape | (rotation << 6));
        if (index >= 0) locId = map.getLocIdsAtLocal(level, localX, localY)[index];
    }
    // There is no loc id in revision 243's zoned LOC_ANIM.
    const key = `${slot},${rotation}`;
    const previous = host.locAnimationOverrides.get(key);
    if (animId >= 0 && preparedLocSequence(locId, shape) === animId) {
        const track = LocAnimated.playPrepared(map?.sceneryAnimations, tile, locId, level, shape, rotation, animId,
            performance.now() - 20);
        if (track) {
            map.sceneryStarts.set(track.key, track.started);
            if (previous) {
                clearLocAnimation(host, x, y, level, shape, rotation);
                scheduleLocGeometryUpdate(host, x >> 6, y >> 6, previous.geometryGroup);
            }
            host.scheduleInteractionFrame?.();
            return;
        }
    }
    const addedId = added?.rotation === rotation ? added.locId : undefined;
    if (previous?.seqId === animId && previous.locId === addedId) {
        if (host.locAnimTimers.has(key)) {
            clearTimeout(host.locAnimTimers.get(key));
            host.locAnimTimers.delete(key);
            onLocAnimationReady(host, [previous]);
        }
        return;
    }
    clearLocAnimation(host, x, y, level, shape, rotation);
    const sequence = host.osrsClient?.seqTypeLoader?.load(animId);
    const duration = (sequence?.frameStep ?? -1) > 0 ? undefined : getLocAnimationDurationMs(sequence);
    const geometryGroup = locGeometryGroup(host, locId) === "loc" ? "loc" : "full";
    const override = {x, y, level, shape, rotation, seqId: animId, duration, geometryGroup,
        locId: addedId, receivedAt};
    host.locAnimationOverrides.set(key, override);
    scheduleLocGeometryUpdate(host, x >> 6, y >> 6, override.geometryGroup);
}

export function onLocAnimationReady(host, overrides) {
    for (const override of overrides) {
        if (override.duration === undefined) continue;
        const {x, y, level, shape, rotation} = override;
        const key = `${locKey(x, y, level, shape)},${rotation}`;
        if (host.locAnimationOverrides.get(key) !== override || host.locAnimTimers.has(key)) continue;
        // The native packet can arrive while this mesh is still queued for cache reads.
        // Give the sequence its playback window from installation.
        const timer = setTimeout(() => {
            if (host.locAnimationOverrides.get(key) !== override) return;
            clearLocAnimation(host, x, y, level, shape, rotation);
            scheduleLocGeometryUpdate(host, x >> 6, y >> 6, override.geometryGroup);
        }, override.duration);
        host.locAnimTimers.set(key, timer);
    }
}

export function getLocAnimationDurationMs(sequence) {
    const cycles = sequence?.skeletalId >= 0 ? Math.max(1, sequence.skeletalDuration | 0)
        : sequence?.frameLengths?.reduce((total, length) => total + Math.max(1, length | 0), 0) ?? 0;
    return cycles > 0 ? Math.max(600, Math.min(10000, cycles * 20 + 120)) : 2400;
}

export function scheduleLocReload(host, mapX, mapY, request) {
    const key = `${mapX},${mapY}`;
    const pending = host.pendingLocReloadMaps ??= new Map();
    const versions = host.locReloadVersions ??= new Map();
    request.revision = (versions.get(key) ?? 0) + 1;
    versions.set(key, request.revision);
    const manager = host.mapManager;
    if (manager?.terrain && !host.instanceHost?.instance) {
        const discarded = discardStreamMap(host.mapLoadHost?.uploadHost, mapX, mapY);
        if (!manager.terrain.has(key)) {
            // A running initial build rechecks its version. Restart only a completed one.
            if (discarded) manager.refreshGrid(key);
            return;
        }
        if (discarded) manager.cancelMapLoad(key);
    }
    pending.set(key, request);
    if (host.pendingLocReloadFlushTimer !== undefined) return;
    host.pendingLocReloadFlushTimer = setTimeout(() => {
        host.pendingLocReloadFlushTimer = undefined;
        if (!pending.size) return;
        const batch = new Map(pending);
        pending.clear();
        if (!manager || host.instanceHost?.instance) {
            for (const id of batch.keys()) clearLocGroup(host, id);
        }
        host.beginLocReloadBatch?.(batch);
    }, host.locReloadFlushDelay ?? LOC_RELOAD_FLUSH_DELAY_MS);
}
