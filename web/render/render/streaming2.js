import gameCache from "../../game-cache.json" with { type: "json" };
import { varReadsMatch } from "../../game/worker/MapSquareCache.js";
import { VarManager } from "../../rs/config/vartype/VarManager.js";
import { snapshotMapInput, createTerrainInput, mapNeighbors, minimapSquare } from "../loader/SdMapLoaderInput.js";
import { loadMap } from "../../game/MapManager.js";
import { getMapSquareId } from "../../rs/map/MapFileIndex.js";
import { WebGLMapSquare } from "../WebGLMapSquare.js";
import { retireUnmatchedRemovals } from "./locs.js";
import { queueStreamMapData } from "./streaming.js";

export { mapNeighbors };

// An edit timer can own a placement delta, never an independent scene rebuild.
// Check the installed inputs directly: canReuseMap relaxes checks during a reload.
export function pendingPlacementReload(renderer, uploadHost, key, source, mesh) {
    const request = renderer.pendingLocReloadMaps?.get(key);
    const delta = request?.placement;
    if (!delta || (request.group !== "door" && request.group !== "loc") ||
        renderer.pendingLocReloadFlushTimer === undefined || !renderer.refreshLocGeometry ||
        renderer.instanceHost?.instance || renderer.mapManager !== uploadHost.mapManager ||
        request.revision !== renderer.locReloadVersions?.get(key) || mesh.reloadVersion !== delta.base ||
        delta.to !== renderer.locMapRevisions.get(key) || delta.from !== source.locRevision ||
        mesh.locRevision !== delta.from || delta.to <= delta.from) return;

    // Cache texture slots and terrain resources belong to a single upload host.
    if (mesh.host !== uploadHost || mesh.worldViewId !== undefined || mesh.borderRevisions?.length !== 0 ||
        !mesh.terrainBuffer || !mesh.indexBuffer || !mesh.heightMapTexture || !mesh.terrainPickTileOffsets ||
        !source.compact || source.farOnly || source.incomplete || source.schema !== 5 ||
        source.revision !== gameCache.revision || source.size !== 64 || !Array.isArray(source.square) || source.square.join(",") !== key ||
        mesh.x !== source.square[0] * 64 || mesh.z !== source.square[1] * 64 ||
        !source.textureScrolls || source.terrainBorder?.length !== 46208 || source.terrainBorderBridges?.length !== 5776 ||
        !Array.isArray(source.planes) || source.planes.length !== 4 ||
        !source.planes.every(plane => plane?.heights?.length === 4096 && plane.renderFlags)) return;
    const vars = renderer.instanceHost?.sceneryVars;
    if (vars && Array.isArray(mesh.selectorReads) && varReadsMatch(VarManager.fromSceneryVars(vars), mesh.selectorReads)) return request;
}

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

export async function queueLoadMap(host, key, scene, windowCurrent, windowSignal, instance, onQueued) {
    const {renderer, mapManager, uploadHost, squareBuildInput, worker, getSquareNpcBundles,
        loadNpcModel, uploadMaterials, registerMinimapData, loadVisibleNpcModels, installLocAnimations} = host;
    const [mx, mz] = scene.square;
    const x = mx * 64, z = mz * 64;
    const existing = (instance?.meshes ?? mapManager.terrain).get(key);
    const version = renderer.locReloadVersions?.get(key);
    const ordinary = scene.pendingBuild;
    const far = scene.farOnly && {mx, mz, key, mapId: getMapSquareId(mx, mz)};
    const margin = scene.downgrade ? 64 : 0;
    let reads;
    const current = () => windowCurrent() && (!far || mapManager.wantsFar(far, margin)) &&
        (instance || version === renderer.locReloadVersions?.get(key) &&
        (scene.locRevision ?? 0) === (renderer.locMapRevisions.get(key) ?? 0) &&
        (!reads || varReadsMatch(VarManager.fromSceneryVars(renderer.instanceHost.sceneryVars), reads)));
    if (!current()) {
        if (!instance && (ordinary || !existing) && windowCurrent()) mapManager.refreshGrid(key);
        return;
    }
    const params = squareBuildInput(key, scene, instance);
    const input = ordinary && snapshotMapInput(params);
    if (ordinary && scene.farOnly) input.farOnly = true;
    const build = ordinary ? ordinaryBuild(input, params.locUpdates.locAnimationOverrides) : params;
    const {edge, locAnimationOverrides} = build;
    let {variantKey} = build;
    // Face visibility can change in either direction as border squares enter or leave.
    if (!ordinary && existing?.variantKey === variantKey && existing.edge === edge) {
        globalThis.sceneProbe?.mark(windowSignal, "reuse");
        existing.sceneryVars = build.minimapVars;
        existing.reloadVersion = version;
        return;
    }

    const npcTypes = [];
    for (const { template, instances } of (instance || input?.farOnly ? [] : getSquareNpcBundles(scene))) {
        if (template && !template.buffer && !template.loading && !template.missing &&
            !(template.retryAt > performance.now())) npcTypes.push(instances[0].type);
    }
    if (ordinary) input.npcTypes = npcTypes;
    const built = ordinary ? loadMap(() => worker.queueLoad("map", input, windowSignal,
        () => mapManager.streamPriority?.(key)), windowSignal)
        : instance?.entityIndex !== undefined ? instance.mapData.get(key) : queueTerrainLoad(worker, {
        ...build, edgeChanged: existing?.edge !== edge, instance: !!instance, npcTypes,
    }, windowSignal).result;
    const staticFrames = npcTypes.map(type =>
        loadNpcModel(type, built.then(square => current() ? square.npcModels.get(type) : {skipped: true})));
    const endActors = globalThis.sceneProbe?.span("terrainAndActors");
    const data = await built;
    if (ordinary) {
        if (!!data.farOnly !== !!input.farOnly) throw new Error("Map detail mismatch");
        reads = data.reads;
        scene = {...data.resident, locRevision: scene.locRevision, farOnly: !!data.farOnly};
        variantKey = JSON.stringify([data.sceneryKey, scene.locRevision, [], input.locUpdates.locAnimationOverrides,
            input.sceneLocUpdates]);
    }
    if (!current()) {
        await Promise.allSettled(staticFrames);
        if (!instance && (ordinary || !existing) && windowCurrent()) mapManager.refreshGrid(key);
        return;
    }
    try {
        globalThis.sceneProbe?.upload(data, "materialsStart");
        await Promise.all([uploadMaterials(data.textures, scene.textureScrolls, current), ...staticFrames]);
        endActors?.();
        globalThis.sceneProbe?.upload(data, "materialsReady", {npcRequests: staticFrames.length});
    } catch (error) {
        if (current()) throw error;
    }
    if (!current()) {
        if (!instance && (ordinary || !existing) && windowCurrent()) mapManager.refreshGrid(key);
        return;
    }
    let square;
    let installed = false;
    try {
        await queueStreamMapData(uploadHost, data, current, getMapSquareId(mx, mz), () => {
            square = new WebGLMapSquare(uploadHost, data, existing);
            Object.assign(square, { x, z, edge, variantKey, locAnimationOverrides,
                sceneryVars: build.minimapVars, reloadVersion: version, locRevision: scene.locRevision ?? 0,
                borderRevisions: build.neighbors.map(source => source ? source.locRevision ?? 0 : undefined),
            });
            square.worldViewId = instance?.entityIndex;
            if (!instance && data.minimapBlobs?.length) {
                renderer.registerMinimapSource(square, {
                    scene: build.sceneLocUpdates ? {square: scene.square} : minimapSquare(scene),
                    sceneLocUpdates: build.sceneLocUpdates, neighbors: build.neighbors.filter(Boolean).map(minimapSquare),
                });
            }
            if (!square.farOnly && square.worldViewId === undefined) registerMinimapData(renderer, square, data);
            if (data.sceneryTracks?.length) {
                square.bytes += installLocAnimations(square, data.sceneryTracks);
                square.updateLocBounds();
            }
            if (instance) {
                square.bytes += square.installInstanceLocTracks(scene.locAnimations ?? []);
                square.updateLocBounds();
                instance.meshes.set(key, square);
            } else {
                getSquareNpcBundles(scene);
                if (ordinary) {
                    square.selectorReads = reads;
                    square.iconReads = data.iconReads;
                    mapManager.retainSquare(key, scene);
                    if (!data.farOnly) retireUnmatchedRemovals(renderer, data.unmatchedRemovals);
                }
                mapManager.setMesh(key, square);
            }
            globalThis.sceneProbe?.install(data, square, windowSignal, key);
            installed = true;
            // A selector can change while this square is still in the worker
            // and therefore absent from the renderer's batch of resident maps.
            const vars = renderer.instanceHost?.sceneryVars;
            if (vars && vars !== (ordinary ? params.sceneryVars : build.minimapVars)) renderer.updateSceneryVars(build.minimapVars ?? {}, vars);
            if (!instance) loadVisibleNpcModels();
            if (!instance) renderer.onLocAnimationReady(locAnimationOverrides.values());
        }, {instance: !!instance, onQueued});
    } finally {
        WebGLMapSquare.cancelPreparedLoad(data);
        if (!installed) globalThis.sceneProbe?.upload(data, "discard");
        if (!installed) square?.delete(existing);
        if (!installed && !instance && (ordinary || !existing) && windowCurrent() && !current()) mapManager.refreshGrid(key);
    }
}

export function queueTerrainLoad(workerPool, build, signal) {
    const input = createTerrainInput(build);
    return { input, result: loadMap(() => workerPool.queueLoad("terrain", input, signal), signal) };
}

export function needsBorderUpdate(source, mesh, incoming) {
    return mesh.borderRevisions.length !== 0 && mapNeighbors(source.square, incoming).some((neighbor, index) =>
        neighbor && mesh.borderRevisions[index] !== (neighbor.locRevision ?? 0));
}
