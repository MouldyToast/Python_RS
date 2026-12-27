import gameCache from "../../game-cache.json" with { type: "json" };
import { varReadsMatch } from "../../game/worker/MapSquareCache.js";
import { VarManager } from "../../rs/config/vartype/VarManager.js";
import { snapshotMapInput, createTerrainInput, mapNeighbors } from "../loader/SdMapLoaderInput.js";
import { loadMap } from "../../game/MapManager.js";
import { getMapSquareId } from "../../rs/map/MapFileIndex.js";
import { WebGLMapSquare } from "../WebGLMapSquare.js";
import { applySquareLocs } from "../loader/SdMapDataLoader.js";
import { loadMap as installMap, resolveLocReloadBatchMap } from "./map.js";
import { clearLocGroup, locUpdateGroup } from "./locs.js";
import { queueStreamMapData } from "./streaming.js";

export { mapNeighbors };

export async function readSquare(renderer, mx, mz, required, requestSignal) {
    const { manifest, mapFileIndex, workerPool } = renderer.osrsClient;
    const entry = manifest.squares?.[`${mx},${mz}`];
    const fromCache = manifest.source === "cache";
    if (!fromCache && (!entry || !new RegExp(`^${mx}-${mz}-[a-f0-9]{64}\\.json$`).test(entry.file))) {
        if (required) throw new Error(`Map square ${mx}, ${mz} has no export.`);
        return undefined;
    }
    if (fromCache && mapFileIndex.getTerrainArchiveId(mx, mz) === -1) {
        if (required) throw new Error(`Map square ${mx}, ${mz} has no terrain.`);
        return undefined;
    }
    const locRevision = renderer.locMapRevisions.get(`${mx},${mz}`) ?? 0;
    const locUpdates = renderer.getLocUpdates(mx, mz);
    const input = fromCache ? {square: [mx, mz], locUpdates} : {url: `/scene/${entry.file}`, required};
    const scene = await loadMap(() => workerPool.queueLoad("square", input, requestSignal), requestSignal);
    if (!scene) return undefined;
    if (scene.schema !== 5 || scene.revision !== gameCache.revision || scene.size !== 64 ||
        scene.square?.[0] !== mx || scene.square?.[1] !== mz) {
        throw new Error(`Scene export does not match map square ${mx}, ${mz}.`);
    }
    scene.locRevision = locRevision;
    return scene;
}

// The worker gets an isolated snapshot. Keep the exact renderer objects
// for onLocAnimationReady, which rejects replaced timers by identity.
export function ordinaryBuild(input, overrides) {
    return {neighbors: [], edge: 0, minimapVars: input.sceneryVars,
        sceneLocUpdates: input.sceneLocUpdates, locAnimationOverrides: new Map(overrides
            .map(loc => [`${loc.x},${loc.y},${loc.level},${loc.shape},${loc.rotation}`, loc]))};
}

export async function queueLoadMap(host, key, {scene, current, signal, instance, onQueued, batchId, request}) {
    if (batchId === undefined) return buildMap(host, key, scene, current, signal, instance, onQueued);
    const {renderer, mapManager} = host;
    const batch = renderer.pendingLocReloadBatches.get(batchId);
    const controller = new AbortController();
    signal = AbortSignal.any([mapManager.signal, controller.signal]);
    const job = {...request, controller, signal, batchId};
    current = job.current = () => !signal.aborted && renderer.activeLocReloads.get(key) === job;
    renderer.activeLocReloads.get(key)?.controller.abort();
    renderer.activeLocReloads.set(key, job);
    globalThis.sceneProbe?.request(mapManager, key, signal, job, job.groups === 3 ? "mixed" : job.group);
    let reason = "obsolete";
    try {
        const square = key.split(",").map(Number);
        while (current()) {
            const source = mapManager.recentSquares.get(key);
            const locRevision = mapManager.getLocRevision(key);
            if (source?.compact || mapManager.completedSquares) {
                scene = {square, locRevision, pendingBuild: true};
            } else if (!source || source.locRevision !== locRevision && !host.locSourceUpdate) {
                scene = await mapManager.readSquare(...square, true, signal);
            } else scene = source;
            if (!current() || !scene) return;
            if (job.revision === renderer.locReloadVersions.get(key) &&
                await buildMap(host, key, scene, current, signal, undefined, undefined, job)) {
                reason = "updated";
                return;
            }
            // A changed version before worker completion retries in the original
            // batch. After handoff to the frame the successor owns its own batch.
            const pending = renderer.pendingLocReloadMaps.get(key);
            if (!current() || !pending || !renderer.pendingLocReloadBatches.get(batchId)?.pendingMapIds.has(key)) return;
            renderer.pendingLocReloadMaps.delete(key);
            Object.assign(job, pending);
        }
    } catch (error) {
        if (current()) {
            reason = "failure";
            console.warn("Could not refresh loc geometry", key, error);
            if (renderer.locReloadVersions.get(key) === job.revision) clearLocGroup(renderer, key);
        }
    } finally {
        if (renderer.pendingLocReloadBatches.get(batchId) === batch) resolveLocReloadBatchMap(host, batchId, key);
        globalThis.sceneProbe?.mark(signal, "terminal", {reason: signal.aborted ? "aborted" : reason});
        if (renderer.activeLocReloads.get(key) === job) {
            renderer.activeLocReloads.delete(key);
            mapManager.trimSquareCache(mapManager.activeSquares);
            mapManager.updateMapLoads();
            mapManager.onDraw();
        }
    }
}

async function buildMap(host, key, scene, windowCurrent, windowSignal, instance, onQueued, job) {
    const {renderer, mapManager, uploadHost, squareBuildInput, worker, getSquareNpcBundles,
        loadNpcModel, uploadMaterials} = host;
    const [mx, mz] = scene.square;
    const mapId = getMapSquareId(mx, mz);
    const existing = (instance?.meshes ?? mapManager.terrain).get(key);
    const version = renderer.locReloadVersions?.get(key);
    const revision = renderer.locMapRevisions.get(key) ?? 0;
    const ordinary = scene.pendingBuild;
    const far = scene.farOnly && {mx, mz, key, mapId};
    const margin = scene.downgrade ? 64 : 0;
    const group = !instance && locUpdateGroup(renderer, key);
    const narrow = job && existing && !existing.farOnly && mapManager.recentSquares.has(key);
    const doorOnly = !!narrow && group === "door" && !renderer.pendingLocGeometryUpdates.has(key);
    const locOnly = !!narrow && group === "loc" && !renderer.pendingDoorLocUpdates.has(key);
    const partial = doorOnly ? "door" : locOnly ? "loc" : undefined;
    let reads;
    const current = () => windowCurrent() && (!far || mapManager.wantsFar(far, margin)) &&
        (instance || version === renderer.locReloadVersions?.get(key) &&
        revision === (renderer.locMapRevisions.get(key) ?? 0) &&
        (!group || !!locUpdateGroup(renderer, key)) &&
        (!reads?.length || varReadsMatch(VarManager.fromSceneryVars(renderer.instanceHost.sceneryVars), reads)));
    const stale = () => {
        if (instance || !windowCurrent()) return;
        if (!job && windowSignal !== renderer.activeLocReloads?.get(key)?.signal) mapManager.refreshGrid(key);
        else if (job && version === renderer.locReloadVersions.get(key) && locUpdateGroup(renderer, key)) {
            renderer.reloadMultiLocSquare(mx, mz, "full");
        }
    };
    if (!current() || !instance && !job && revision !== (scene.locRevision ?? 0)) return stale();
    const locSourceUpdate = job && !ordinary && scene.locRevision !== revision
        ? host.locSourceUpdate(mx, mz, revision) : undefined;
    const params = squareBuildInput(key, scene, instance, locSourceUpdate);
    params.hdMaterials = renderer.osrsClient?.clientPlugins?.hdEnabled?.() ?? false;
    if (job) {
        Object.assign(params, {doorOnly, locOnly, locSourceUpdate, pendingChange: true});
        if (!ordinary) params.locUpdate = partial;
        if (partial) params.residentAnimations = new Set(existing?.sceneryAnimations.map(track => track.geometryKey));
    }
    const input = ordinary && snapshotMapInput(params);
    if (ordinary && scene.farOnly) input.farOnly = true;
    const build = ordinary ? ordinaryBuild(input, params.locUpdates.locAnimationOverrides) : params;
    if (!job && !ordinary && existing?.variantKey === build.variantKey && existing.edge === build.edge) {
        globalThis.sceneProbe?.mark(windowSignal, "reuse");
        existing.sceneryVars = build.minimapVars;
        existing.reloadVersion = version;
        return true;
    }

    const npcTypes = [];
    for (const { template, instances } of (instance || partial || input?.farOnly ? [] : getSquareNpcBundles(scene))) {
        if (template && !template.buffer && !template.loading && !template.missing &&
            !(template.retryAt > performance.now())) npcTypes.push(instances[0].type);
    }
    if (ordinary) input.npcTypes = npcTypes;
    const dispatch = () => worker.queueLoad("map", input, windowSignal, () => mapManager.streamPriority?.(key));
    const built = ordinary ? dispatch()
        : instance?.entityIndex !== undefined ? instance.mapData.get(key) : queueTerrainLoad(worker, {
            ...build, edgeChanged: !partial && (!!job || existing?.edge !== build.edge), instance: !!instance, npcTypes,
        }, windowSignal, !!instance).result;
    const staticFrames = npcTypes.map(type =>
        loadNpcModel(type, built.then(square => current() ? square.npcModels.get(type) : {skipped: true})));
    const endActors = globalThis.sceneProbe?.span("terrainAndActors");
    let data;
    try {
        data = await built;
        if (!data) throw new Error(`Missing geometry for ${key}`);
    } catch (error) {
        await Promise.allSettled(staticFrames);
        if (current()) throw error;
        return stale();
    }
    let installed = false;
    try {
        if (ordinary) {
            if (!!data.farOnly !== !!input.farOnly) throw new Error("Map detail mismatch");
            scene = partial ? {...mapManager.recentSquares.get(key), square: scene.square, locRevision: revision,
                textureScrolls: data.textureScrolls} : {...data.resident, locRevision: revision, farOnly: !!data.farOnly};
        } else if (data.locSource) scene = applySquareLocs(scene, data.locSource);
        if (ordinary || data.locSource) {
            build.variantKey = JSON.stringify([data.sceneryKey, scene.locRevision,
                build.neighbors.map(source => source?.locRevision), [...build.locAnimationOverrides.values()],
                build.sceneLocUpdates]);
        }
        reads = [...(build.reads ?? []), ...(data.reads ?? [])];
        if (!current()) {
            await Promise.allSettled(staticFrames);
            return false;
        }
        globalThis.sceneProbe?.upload(data, "materialsStart");
        await Promise.all([uploadMaterials(data.textures, scene.textureScrolls, current), ...staticFrames]);
        endActors?.();
        globalThis.sceneProbe?.upload(data, "materialsReady", {npcRequests: staticFrames.length});
        if (!current()) return false;
        const apply = () => installMap(host, key, data, {scene, build, instance, version, reads,
            signal: windowSignal, partial, existing, varsAtDispatch: ordinary ? params.sceneryVars : build.minimapVars});
        if (job) {
            const queued = Promise.withResolvers();
            resolveLocReloadBatchMap(host, job.batchId, key, {key, mapId, batchId: job.batchId,
                data, current, apply, resolve: queued.resolve, reject: queued.reject});
            installed = await queued.promise;
        } else {
            installed = await queueStreamMapData(uploadHost, data, current, mapId, apply, {instance: !!instance, onQueued});
        }
        return installed;
    } finally {
        WebGLMapSquare.cancelPreparedLoad(data);
        if (!installed) globalThis.sceneProbe?.upload(data, "discard");
        if (!installed && !current()) stale();
    }
}

export function queueTerrainLoad(workerPool, build, signal, retry = true) {
    const input = createTerrainInput(build);
    const dispatch = () => workerPool.queueLoad("terrain", input, signal);
    return {input, result: retry ? loadMap(dispatch, signal) : dispatch()};
}

export function needsBorderUpdate(source, mesh, incoming) {
    return mesh.borderRevisions.length !== 0 && mapNeighbors(source.square, incoming).some((neighbor, index) =>
        neighbor && mesh.borderRevisions[index] !== (neighbor.locRevision ?? 0));
}
