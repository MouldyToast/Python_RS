import { WebGLMapSquare } from "../WebGLMapSquare.js";
import { queueStreamMapData } from "./streaming.js";
import { clearLocGroup } from "./locs.js";
import { LocAnimated } from "../loc/LocAnimated.js";

// Keep live override identities on the renderer. Only the worker receives copies.
async function buildInstance(host, instance, signal, current, apply, locUpdate, residentAnimations) {
    const {templateChunks, regionX, regionY} = instance;
    const {renderer, sceneryVars, textureIdIndexMap, textureSize, smoothTerrain, minimizeDrawCalls} = host;
    const locUpdates = host.getLocUpdates?.();
    const overrides = new Map(locUpdates?.locAnimationOverrides?.map(loc =>
        [`${loc.x},${loc.y},${loc.level},${loc.shape},${loc.rotation}`, loc]));
    const result = await host.workerPool.queueLoad("instance-terrain", {
        instance: {templateChunks, regionX, regionY}, sceneryVars, locUpdates, locUpdate, residentAnimations,
        reuseMinimapTerrain: !!instance.applied && !!host.instanceTerrain?.minimapMap,
        textureIdIndexMap, textureSize, smoothTerrain, minimizeDrawCalls, loadedTextureIds: new Set(host.layers.keys()),
        level: renderer.getPlayerRawPlane(), roofCutawayGeometry: renderer.roofCutawayGeometry,
        hdMaterials: renderer.osrsClient?.clientPlugins?.hdEnabled?.() ?? false,
    }, signal);
    if (!current()) return false;
    const {data, textureScrolls} = result;
    await host.uploadMaterials(data.textures, textureScrolls, current);
    if (!current()) return false;
    // The frame queue owns staged buffers until this callback takes them.
    return queueStreamMapData(host.uploadHost, data, current, undefined, () => {
        const square = apply(result, overrides, sceneryVars);
        globalThis.sceneProbe?.install(data, square, signal, "instance");
        host.onLocAnimationReady?.(overrides.values());
        host.scheduleDraw();
    }, {instance: true});
}

export async function loadInstanceScene(host, templateChunks, regionX, regionY) {
    let instance = host.instance;
    if (!instance || instance.templateChunks !== templateChunks ||
        instance.regionX !== regionX || instance.regionY !== regionY) {
        clearTimeout(instance?.locRebuildTimer);
        instance?.controller.abort();
        instance?.ready.resolve(false);
        instance = {templateChunks, regionX, regionY, controller: new AbortController(),
            started: 0, applied: 0, pending: 0, ready: Promise.withResolvers()};
        host.instance = instance;
    } else if (!instance.pending && !instance.applied) {
        // A failed first load has already resolved its waiters.
        instance.ready = Promise.withResolvers();
    }
    instance.locReload?.controller.abort();
    clearTimeout(instance.locRebuildTimer);
    instance.locRebuildTimer = undefined;
    const build = ++instance.started;
    const probeId = globalThis.sceneProbe?.view(instance.controller.signal, "instance", build, regionX, regionY);
    instance.pending++;
    const signal = instance.controller.signal;
    const current = () => !signal.aborted && host.instance === instance && build > instance.applied;
    let installed = false;
    try {
        await new Promise(resolve => setTimeout(resolve, 0));
        if (!current()) return;
        // Replayed zones in the rebuild packet batch are already in this
        // snapshot. Consume their queued notifications, leaving later edits live.
        const renderer = host.renderer;
        for (const key of renderer.pendingLocReloadMaps?.keys() ?? []) clearLocGroup(renderer, key);
        renderer.pendingLocReloadMaps?.clear();
        instance.sampledLocUpdates = true;
        installed = await buildInstance(host, instance, signal, current, (result, overrides, vars) => {
            const {data, source, minimapMap, locAnimations} = result;
            const square = new WebGLMapSquare(host.uploadHost, data);
            Object.assign(square, {x: source.baseX, z: source.baseZ, size: source.size,
                locAnimationOverrides: overrides, sceneryVars: vars});
            const previous = host.instanceTerrain?.meshes.get("instance");
            try {
                square.bytes += square.installInstanceLocTracks(locAnimations ?? []);
                square.updateLocBounds();
                if (previous?.locTracks.length) LocAnimated.carryOver(previous.locTracks, square.locTracks);
                if (!previous) host.mapManager?.clearMaps();
                if (instance.applied && minimapMap?.minimapLayers && !minimapMap.minimapBlobs) {
                    renderer.minimapRequests.delete(host.instanceTerrain.minimapMap);
                } else host.osrsClient?.clearMinimapImageUrls();
                clearInstanceIcons(host);
                if (minimapMap) renderer.registerMinimapData(minimapMap, minimapMap);
            } catch (error) {
                square.delete();
                throw error;
            }
            host.instanceTerrain = {sources: new Map([["instance", source]]),
                meshes: new Map([["instance", square]]), minimapMap};
            if (host.mapManager) host.mapManager.renderMeshes = host.instanceTerrain.meshes;
            previous?.delete();
            instance.applied = build;
            host.osrsClient?.rehomeNpcs();
            globalThis.sceneProbe?.publishInstance(instance, build, probeId);
            instance.ready.resolve(true);
            return square;
        });
    } catch (error) {
        if (current()) throw error;
    } finally {
        globalThis.sceneProbe?.event("viewEnd", {id: probeId, installed, aborted: signal.aborted});
        if (--instance.pending === 0 && !instance.applied) instance.ready.resolve(false);
    }
}

export function rebuildInstanceGeometry(host) {
    const instance = host.instance;
    if (!instance) return;
    clearTimeout(instance.locRebuildTimer);
    instance.locReload?.controller.abort();
    instance.controller.abort();
    instance.ready.resolve(false);
    host.instance = undefined;
    const {templateChunks, regionX, regionY} = instance;
    void loadInstanceScene(host, templateChunks, regionX, regionY)
        .catch(error => console.warn("Could not rebuild instance geometry", error));
}

export function scheduleInstanceLocRebuild(host, instance) {
    clearTimeout(instance.locRebuildTimer);
    instance.locRebuildTimer = setTimeout(() => {
        instance.locRebuildTimer = undefined;
        if (host.instance !== instance) return;
        const {templateChunks, regionX, regionY} = instance;
        void loadInstanceScene(host, templateChunks, regionX, regionY)
            .catch(error => console.warn("Could not rebuild instance locs", error));
    }, 100);
}

export async function scheduleInstanceLocUpdate(host, batch) {
    const instance = host.instance;
    // The initial build samples the entire packet batch after the rebuild packet.
    if (!instance?.sampledLocUpdates) return;
    const displayed = host.instanceTerrain;
    const square = displayed?.meshes.get("instance");
    const groups = new Set([...batch.values()].map(request => request.group));
    const previous = instance.locReload;
    if (previous) {
        groups.add(previous.group);
        previous.controller.abort();
    }
    const group = groups.size === 1 ? groups.values().next().value : "full";
    if (group === "full" || !instance.applied || !square ||
        instance.pending || instance.locRebuildTimer !== undefined) {
        scheduleInstanceLocRebuild(host, instance);
        return;
    }

    const controller = new AbortController();
    const pending = {controller, group};
    instance.locReload = pending;
    const signal = AbortSignal.any([instance.controller.signal, controller.signal]);
    const current = () => !signal.aborted && host.instanceTerrain === displayed;
    try {
        const animations = group === "loc" ? new Set(square.locTracks.map(track => track.geometryKey)) : undefined;
        globalThis.sceneProbe?.view(signal, "instanceEdit", instance.applied, instance.regionX, instance.regionY);
        await buildInstance(host, instance, signal, current, ({data, minimapMap, locAnimations}, overrides, vars) => {
            square.bytes += group === "door" ? square.refreshDoorGeometry(data)
                : square.refreshLocGeometry(data, [], locAnimations ?? []);
            if (group === "loc") square.locGeometryRevision = (square.locGeometryRevision ?? 0) + 1;
            square.locAnimationOverrides = overrides;
            square.sceneryVars = vars;
            const map = displayed.minimapMap;
            if (map && minimapMap) {
                for (const [level, plane] of minimapMap.source.planes.entries()) {
                    map.source.planes[level].locPlacements = plane.locPlacements;
                }
                map.reads = minimapMap.reads;
                host.renderer.minimapRequests.delete(map);
                host.renderer.registerMinimapData(map, minimapMap);
                host.osrsClient?.onMinimapRender?.(true);
            }
            return square;
        }, group, animations);
    } catch (error) {
        if (current()) {
            scheduleInstanceLocRebuild(host, instance);
            throw error;
        }
    } finally {
        globalThis.sceneProbe?.mark(signal, "viewEnd", {aborted: signal.aborted});
        if (instance.locReload === pending) instance.locReload = undefined;
    }
}

function clearInstanceIcons(host) {
    const map = host.instanceTerrain?.minimapMap;
    if (map && host.renderer.instanceHost === host) {
        host.renderer.clearMinimapIconsForMap(map.x >> 6, map.z >> 6);
    }
}

export function clearInstance(host) {
    clearTimeout(host.instance?.locRebuildTimer);
    host.instance?.controller.abort();
    host.instance?.ready.resolve(false);
    host.instance = undefined;
    const installed = host.instanceTerrain;
    installed?.meshes.get("instance")?.delete();
    if (installed && host.mapManager?.renderMeshes === installed.meshes) {
        host.mapManager.renderMeshes = host.mapManager.terrain;
        if (host.mapManager.visibleMaps) host.mapManager.visibleMaps.length = host.mapManager.visibleMapCount = 0;
    }
    clearInstanceIcons(host);
    host.instanceTerrain = undefined;
    if (installed) {
        host.osrsClient?.clearMinimapImageUrls();
        host.osrsClient?.rehomeNpcs();
    }
    host.scheduleDraw?.();
}
