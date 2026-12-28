// Adapted from TSPS client/render/render/map.ts. See web/runelite/LICENSE-TSPS.
import { getMapPlaneId, getMapSquareId } from "../../rs/map/MapFileIndex.js";
import { WebGLMapSquare } from "../WebGLMapSquare.js";
import { minimapSquare } from "../loader/SdMapLoaderInput.js";
import { clearLocGroup, locUpdateGroup, retireUnmatchedRemovals } from "./locs.js";
import { cancelPendingMapUploads, discardQueuedMap, discardStreamMap } from "./streaming.js";
import { queueLoadMap } from "./streaming2.js";

export function resolveLocReloadBatchMap(host, id, key, next) {
    const {renderer, uploadHost} = host;
    const batch = renderer.pendingLocReloadBatches.get(id);
    if (!batch?.pendingMapIds.delete(key)) {
        if (next) discardQueuedMap(next);
        return;
    }
    if (next) batch.loaded.set(key, next);
    if (batch.pendingMapIds.size) return;
    renderer.pendingLocReloadBatches.delete(id);
    for (const key of batch.mapIds) {
        const ready = batch.loaded.get(key);
        if (!ready) continue;
        uploadHost.mapsToLoad.push(ready);
        renderer.queuedLocReloadBatchByMap.set(key, id);
        globalThis.sceneProbe?.upload(ready.data, "uploadQueue", {depth: uploadHost.mapsToLoad.length});
    }
    if (batch.loaded.size) uploadHost.scheduleDraw();
}

export function beginLocReloadBatch(host, maps) {
    if (!maps.size) return;
    const {renderer} = host;
    const id = renderer.nextLocReloadBatchId++;
    const ordered = Array.from(maps, ([key, request]) => ({
        key, request, mapId: getMapSquareId(...key.split(",").map(Number)),
    })).sort((a, b) => a.mapId - b.mapId);
    const mapIds = ordered.map(entry => entry.key);
    renderer.pendingLocReloadBatches.set(id, {id, mapIds, pendingMapIds: new Set(mapIds), loaded: new Map()});
    for (const {key, request} of ordered) {
        void queueLoadMap(host, key, {batchId: id, request});
    }
}

export function cancelLocReload(host, key) {
    const {renderer, uploadHost} = host;
    renderer.pendingLocReloadMaps.delete(key);
    clearLocGroup(renderer, key);
    renderer.locReloadVersions.delete(key);
    renderer.activeLocReloads.get(key)?.controller.abort();
    renderer.activeLocReloads.delete(key);
    renderer.queuedLocReloadBatchByMap.delete(key);
    for (const batch of renderer.pendingLocReloadBatches.values()) {
        const next = batch.loaded.get(key);
        if (next) {
            batch.loaded.delete(key);
            discardQueuedMap(next);
        }
        resolveLocReloadBatchMap(host, batch.id, key);
    }
    for (let i = uploadHost.mapsToLoad.length - 1; i >= 0; i--) {
        if (uploadHost.mapsToLoad[i].key === key) discardQueuedMap(uploadHost.mapsToLoad.splice(i, 1)[0]);
    }
    discardStreamMap(uploadHost, ...key.split(",").map(Number));
}

export function clearMaps({renderer, uploadHost}) {
    clearTimeout(renderer.pendingLocReloadFlushTimer);
    renderer.pendingLocReloadFlushTimer = undefined;
    for (const job of renderer.activeLocReloads.values()) job.controller.abort();
    for (const batch of renderer.pendingLocReloadBatches.values()) {
        for (const next of batch.loaded.values()) discardQueuedMap(next);
    }
    renderer.activeLocReloads.clear();
    renderer.pendingLocReloadBatches.clear();
    renderer.nextLocReloadBatchId = 1;
    renderer.queuedLocReloadBatchByMap.clear();
    renderer.pendingLocReloadMaps.clear();
    renderer.pendingLocUpdates.clear();
    renderer.pendingDoorLocUpdates.clear();
    renderer.pendingLocGeometryUpdates.clear();
    renderer.locReloadVersions.clear();
    cancelPendingMapUploads(uploadHost);
    renderer.minimapIcons.clear();
}

export function getMinimapIcons(host, mapX, mapY, level = 0) {
    return host.minimapIcons.get(getMapPlaneId(mapX, mapY, level));
}

function reloadWholeSquare(host, key) {
    const {renderer, mapManager} = host;
    clearLocGroup(renderer, key);
    renderer.pendingLocUpdates.add(key);
    const square = key.split(",").map(Number);
    if (renderer.instanceHost?.instance) {
        renderer.reloadMultiLocSquare(...square, "full");
        return;
    }
    // Re-enter dispatch without a batch ID. Only a batch can request a partial product.
    const job = renderer.activeLocReloads.get(key);
    const scene = mapManager.recentSquares.get(key);
    const source = mapManager.completedSquares ? {square, pendingBuild: true, locRevision: mapManager.getLocRevision(key)} : scene;
    if (!source || !job) {
        mapManager.refreshGrid(key);
        return false;
    }
    return queueLoadMap(host, key, {scene: source, current: job.current, signal: job.signal});
}

export function loadMap(host, key, data, {scene, build, instance, version, reads, signal, partial, existing, varsAtDispatch}) {
    const {renderer, mapManager, uploadHost, installLocAnimations} = host;
    const group = !instance && locUpdateGroup(renderer, key);
    const resident = !instance && mapManager.terrain.get(key);
    if (partial && (partial !== group || !resident || resident !== existing || !mapManager.recentSquares.has(key))) {
        WebGLMapSquare.cancelPreparedLoad(data);
        return reloadWholeSquare(host, key);
    }
    const [mx, mz] = scene.square;
    const {edge, variantKey, locAnimationOverrides, minimapVars} = build;
    const refresh = group && resident;
    let square = resident, byteDelta = 0;
    if (refresh) {
        const end = globalThis.sceneProbe?.span("partialInstall");
        byteDelta = partial === "door" ? square.refreshDoorGeometry(data)
            : partial === "loc" ? installLocAnimations(square, data.sceneryTracks ?? [], data)
            : square.refreshSceneGeometry(data, installLocAnimations);
        if (partial !== "door") square.locGeometryRevision = (square.locGeometryRevision ?? 0) + 1;
        end?.();
    } else {
        square = new WebGLMapSquare(uploadHost, data, existing);
        try {
            if (data.sceneryTracks?.length) {
                square.bytes += installLocAnimations(square, data.sceneryTracks);
                square.updateLocBounds();
            }
            if (instance) {
                square.bytes += square.installInstanceLocTracks(scene.locAnimations ?? []);
                square.updateLocBounds();
            }
        } catch (error) {
            square.delete(existing);
            throw error;
        }
    }
    Object.assign(square, {x: mx * 64, z: mz * 64, locAnimationOverrides,
        sceneryVars: minimapVars, reloadVersion: version, locRevision: scene.locRevision ?? 0,
        worldViewId: instance?.entityIndex});
    if (!partial) {
        square.edge = edge;
        square.borderRevisions = build.neighbors.map(source => source ? source.locRevision ?? 0 : undefined);
    }
    if (square.edge === edge) square.variantKey = variantKey;
    if (!instance && (data.minimapTerrain?.length || data.minimapLayers)) {
        // A full replacement can carry just one floor. Other cached floors
        // must be rebuilt from the replacement source on first use.
        if (data.minimapTerrain?.length) renderer.osrsClient.releaseMinimapFloors(mx, mz);
        renderer.registerMinimapSource(square, {
            scene: build.sceneLocUpdates ? {square: scene.square} : minimapSquare(scene),
            minimapVars, sceneLocUpdates: build.sceneLocUpdates, neighbors: build.neighbors.filter(Boolean).map(minimapSquare),
        });
    }
    if (!instance && !square.farOnly) {
        renderer.registerMinimapData(square, data);
        if (refresh && (data.minimapIcons || data.minimapLayers)) renderer.osrsClient?.onMinimapRender?.(true);
    }
    if (instance) instance.meshes.set(key, square);
    else {
        host.getSquareNpcBundles(scene);
        if (partial !== "door") square.iconReads = data.iconReads ?? data.reads;
        square.selectorReads = partial === "door" ? [...reads, ...(square.iconReads ?? [])] : reads;
        if (!data.farOnly) retireUnmatchedRemovals(renderer, data.unmatchedRemovals);
        mapManager.addMap(key, square, scene, byteDelta);
        clearLocGroup(renderer, key);
        renderer.pendingLocReloadMaps?.delete(key);
    }
    globalThis.sceneProbe?.install(data, square, signal, key);
    const vars = renderer.instanceHost?.sceneryVars;
    if (vars && vars !== varsAtDispatch) renderer.updateSceneryVars(minimapVars ?? {}, vars);
    if (!instance) {
        host.loadVisibleNpcModels();
        renderer.onLocAnimationReady(locAnimationOverrides.values());
    }
    return true;
}
