import { LocAnimated } from "../loc/LocAnimated.js";

// An instance owns its destination meshes as a unit until the next scene installs.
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
    }
    instance.locReload?.controller.abort();
    clearTimeout(instance.locRebuildTimer);
    instance.locRebuildTimer = undefined;
    const build = ++instance.started;
    const probeId = globalThis.sceneProbe?.view(instance.controller.signal, "instance", build, regionX, regionY);
    instance.pending++;
    const signal = instance.controller.signal;
    const current = () => !signal.aborted && build > instance.applied;
    const meshes = new Map();
    let installed = false;
    try {
        await new Promise(resolve => setTimeout(resolve, 0));
        if (!current()) return;
        const locUpdates = host.getLocUpdates?.();
        instance.sampledLocUpdates = true;
        const {squares: sources, minimapMap} = await host.workerPool.queueLoad("instance-terrain", {
            instance: {templateChunks, regionX, regionY}, sceneryVars: host.sceneryVars, locUpdates,
        }, signal);
        for (const [key, square] of sources) {
            if (!current()) return;
            if (square.hasTemplate) await host.installSquare(key, square, current, signal, {sources, meshes, locAnimationOverrides: locUpdates?.locAnimationOverrides});
        }
        if (!current()) return;
        globalThis.sceneProbe?.publishInstance(instance, build, probeId);
        replaceSceneWithInstance(host, instance, build, sources, meshes, minimapMap);
        installed = true;
    } catch (error) {
        if (current()) throw error;
    } finally {
        globalThis.sceneProbe?.event("viewEnd", {id: probeId, installed, aborted: signal.aborted});
        if (!installed) releaseMeshes(meshes);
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
    const groups = new Set([...batch.values()].map(request => request.group));
    const previous = instance.locReload;
    if (previous) {
        groups.add(previous.group);
        previous.controller.abort();
    }
    const group = groups.size === 1 ? groups.values().next().value : "full";
    if (group === "full" || !instance.applied || !displayed?.meshes.size ||
        instance.pending || instance.locRebuildTimer !== undefined) {
        scheduleInstanceLocRebuild(host, instance);
        return;
    }

    const controller = new AbortController();
    const pending = {controller, group};
    instance.locReload = pending;
    const signal = AbortSignal.any([instance.controller.signal, controller.signal]);
    const current = () => !signal.aborted && host.instanceTerrain === displayed;
    const {templateChunks, regionX, regionY} = instance;
    const locUpdates = host.getLocUpdates?.();
    try {
        const residentAnimations = group === "loc" ? new Set([...displayed.meshes.values()]
            .flatMap(square => square.locTracks.map(track => track.geometryKey))) : undefined;
        globalThis.sceneProbe?.view(signal, "instanceEdit", instance.applied, regionX, regionY);
        const {squares: updates, minimapMap} = await host.workerPool.queueLoad("instance-terrain", {
            instance: {templateChunks, regionX, regionY}, sceneryVars: host.sceneryVars,
            locUpdates, locUpdate: group, residentAnimations,
        }, signal);
        if (!current()) return;
        for (const [key, update] of updates) {
            if (update.hasTemplate && !displayed.meshes.has(key)) {
                scheduleInstanceLocRebuild(host, instance);
                return;
            }
        }
        const sources = new Map(displayed.sources);
        for (const [key, update] of updates) {
            const source = displayed.sources.get(key);
            sources.set(key, {...source, collisionDatas: update.collisionDatas,
                planes: source.planes.map((plane, level) => ({...plane,
                    locPlacements: update.planes[level].locPlacements ?? [],
                    staticLocs: [
                        ...(plane.staticLocs ?? []).filter(loc => !!loc.door !== (group === "door")),
                        ...(update.planes[level].staticLocs ?? []),
                    ],
                })),
                locAnimations: group === "loc" ? update.locAnimations : source.locAnimations,
                textures: {...source.textures, ...update.textures},
                textureScrolls: {...source.textureScrolls, ...update.textureScrolls},
            });
        }
        const work = await Promise.allSettled([...displayed.meshes].map(async ([key, square]) => {
            await host.reloadLocGeometry(key, sources.get(key), current, signal, square, group,
                {sources, locAnimationOverrides: locUpdates?.locAnimationOverrides});
            if (current()) displayed.sources.set(key, sources.get(key));
        }));
        const failed = work.find(item => item.status === "rejected");
        if (failed && current()) throw failed.reason;
        if (current() && displayed.minimapMap && minimapMap) {
            // The worker projects the entire destination, including rotated
            // chunks and bridge links. Keep its terrain for late floor requests.
            const map = displayed.minimapMap;
            for (const [level, plane] of minimapMap.source.planes.entries()) {
                map.source.planes[level].locPlacements = plane.locPlacements;
            }
            host.renderer.minimapRequests.delete(map);
            host.renderer.registerMinimapData(map, minimapMap);
            host.osrsClient?.onMinimapRender?.(true);
        }
    } catch (error) {
        if (current()) throw error;
    } finally {
        globalThis.sceneProbe?.mark(signal, "viewEnd", {aborted: signal.aborted});
        if (instance.locReload === pending) instance.locReload = undefined;
    }
}

function replaceSceneWithInstance(host, instance, build, sources, meshes, minimapMap) {
    for (const [key, square] of meshes) {
        const previous = host.instanceTerrain?.meshes.get(key);
        if (!previous?.locTracks?.length) continue;
        LocAnimated.carryOver(previous.locTracks, square.locTracks);
    }
    // Keep the suspended world drawn until its instance replacement is complete.
    if (!host.instanceTerrain) host.mapManager?.clearMaps();
    releaseMeshes(host.instanceTerrain?.meshes);
    host.osrsClient?.clearMinimapImageUrls();
    clearInstanceIcons(host);
    if (minimapMap) host.renderer.registerMinimapData(minimapMap, minimapMap);
    host.instanceTerrain = {sources, meshes, minimapMap};
    if (host.onLocAnimationReady) {
        for (const square of meshes.values()) host.onLocAnimationReady(square.locAnimationOverrides.values());
    }
    host.osrsClient?.rehomeNpcs();
    instance.applied = build;
    instance.ready.resolve(true);
    host.scheduleDraw();
}

function clearInstanceIcons(host) {
    const map = host.instanceTerrain?.minimapMap;
    if (map && host.renderer.instanceHost === host) {
        host.renderer.clearMinimapIconsForMap(map.x >> 6, map.z >> 6);
    }
}

function releaseMeshes(meshes) {
    if (meshes) for (const mesh of meshes.values()) mesh.delete();
}

export function clearInstance(host) {
    clearTimeout(host.instance?.locRebuildTimer);
    host.instance?.controller.abort();
    host.instance?.ready.resolve(false);
    host.instance = undefined;
    releaseMeshes(host.instanceTerrain?.meshes);
    const installed = host.instanceTerrain;
    clearInstanceIcons(host);
    host.instanceTerrain = undefined;
    if (installed) {
        host.osrsClient?.clearMinimapImageUrls();
        host.osrsClient?.rehomeNpcs();
    }
    host.scheduleDraw?.();
}
