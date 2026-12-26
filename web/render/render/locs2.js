import { LOC_RELOAD_FLUSH_DELAY_MS } from "./constants.js";
import { LocAnimated } from "../loc/LocAnimated.js";
import { preparedLocSequence } from "../../rs/scene/LocPacketAnimation.js";
import { clearLocAnimation, locGeometryGroup, locKey, scheduleLocGeometryUpdate } from "./locs.js";

export function onLocDel(host, tile, level, shape, rotation) {
    const {x, y} = tile;
    const key = locKey(x, y, level, shape);
    const added = host.addedLocs.get(key);
    const map = host.mapManager?.getMapForWorldTile(x, y);
    let removedId;
    if (added?.rotation === rotation) removedId = added.locId;
    else if (map) {
        const localX = x - map.getRenderBaseTileX(), localY = y - map.getRenderBaseTileY();
        const ids = map.getLocIdsAtLocal(level, localX, localY);
        const typeRots = map.getLocTypeRotsAtLocal(level, localX, localY);
        const index = typeRots.indexOf(shape | (rotation << 6));
        if (index >= 0) removedId = ids[index];
    }
    const overrideKey = `${key},${rotation},${removedId ?? -1}`;
    const animated = host.locAnimationOverrides.get(`${key},${rotation}`);
    if (!added && !animated && host.locOverrides.has(overrideKey)) return;
    clearLocAnimation(host, x, y, level, shape, rotation);
    host.addedLocs.delete(key);
    // Only hide the added loc's own static replay. Its replaced cache slots return.
    host.locOverrides.set(overrideKey, {x, y, level, shape, rotation, locId: removedId});
    scheduleLocGeometryUpdate(host, x, y, animated?.geometryGroup === "full"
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
                scheduleLocReload(host, x, y, previous.geometryGroup);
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
    scheduleLocReload(host, x, y, override.geometryGroup);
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
            scheduleLocReload(host, x, y, override.geometryGroup);
        }, override.duration);
        host.locAnimTimers.set(key, timer);
    }
}

export function getLocAnimationDurationMs(sequence) {
    const cycles = sequence?.skeletalId >= 0 ? Math.max(1, sequence.skeletalDuration | 0)
        : sequence?.frameLengths?.reduce((total, length) => total + Math.max(1, length | 0), 0) ?? 0;
    return cycles > 0 ? Math.max(600, Math.min(10000, cycles * 20 + 120)) : 2400;
}

export function scheduleLocReload(host, x, y, group = "loc", placement) {
    const key = `${x >> 6},${y >> 6}`;
    const pending = host.pendingLocReloadMaps ??= new Map();
    const versions = host.locReloadVersions ??= new Map();
    const previous = pending.get(key);
    const base = versions.get(key);
    const revision = (base ?? 0) + 1;
    versions.set(key, revision);
    const request = {revision, group: previous && previous.group !== group ? "full" : group};
    // Only a continuous run of like placement edits explains both revision changes.
    // A border, animation or selector reload in this timer invalidates that proof.
    if (placement && (request.group === "door" || request.group === "loc")) {
        // A superseded owner can finish just before the next timer fires.
        const prior = previous ?? host.mapManager?.pendingLocReloads?.get(key)?.deferred;
        if (!prior) request.placement = {...placement, base};
        else if (prior.group === group && prior.revision === base && prior.placement?.to === placement.from) {
            request.placement = {...prior.placement, to: placement.to};
        }
    }
    if (globalThis.sceneProbe) {
        // Keep the cause of a full refresh without changing its worker mode.
        request.groups = (previous?.groups ?? 0) | (group === "door" ? 1 : group === "loc" ? 2 : 0);
    }
    pending.set(key, request);
    if (host.pendingLocReloadFlushTimer !== undefined) return;
    host.pendingLocReloadFlushTimer = setTimeout(() => {
        host.pendingLocReloadFlushTimer = undefined;
        const batch = new Map(pending);
        pending.clear();
        const manager = host.mapManager;
        try {
            host.refreshLocGeometry?.(batch);
        } finally {
            // beginLocReloadBatch takes ownership in microtasks. Resume any
            // admissions left behind if the renderer or a batch member vanished.
            if (manager?.deferredLocLoads?.size) queueMicrotask(() => manager.resumeDeferredLocLoads());
        }
    }, host.locReloadFlushDelay ?? LOC_RELOAD_FLUSH_DELAY_MS);
}
