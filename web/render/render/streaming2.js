import gameCache from "../../game-cache.json" with { type: "json" };
import { collectBorderScenery } from "../../rs/scene/SceneNormals.js";
import { loadMap } from "../../game/MapManager.js";
import { getMapSquareId } from "../../rs/map/MapFileIndex.js";
import { WebGLMapSquare } from "../WebGLMapSquare.js";
import { queueStreamMapData } from "./streaming.js";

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

export async function queueLoadMap(host, key, scene, windowCurrent, windowSignal, instance, onQueued) {
    const {renderer, mapManager, uploadHost, squareBuildInput, worker, getSquareNpcBundles,
        loadNpcModel, uploadMaterials, registerMinimapData, loadVisibleNpcModels, installLocAnimations} = host;
    const [mx, mz] = scene.square;
    const x = mx * 64, z = mz * 64;
    const existing = (instance?.meshes ?? mapManager.terrain).get(key);
    const version = renderer.locReloadVersions?.get(key);
    const current = () => windowCurrent() && (instance || version === renderer.locReloadVersions?.get(key) &&
        (scene.locRevision ?? 0) === (renderer.locMapRevisions.get(key) ?? 0));
    if (!current()) {
        if (!instance && !existing && windowCurrent()) mapManager.refreshGrid();
        return;
    }
    const build = squareBuildInput(key, scene, instance);
    const {edge, variantKey, locAnimationOverrides} = build;
    // Face visibility can change in either direction as border squares enter or leave.
    if (existing?.variantKey === variantKey && existing.edge === edge) {
        existing.sceneryVars = build.minimapVars;
        existing.reloadVersion = version;
        return;
    }

    const npcTypes = [];
    for (const { template, instances } of (instance ? [] : getSquareNpcBundles(scene))) {
        if (template && !template.buffer && !template.loading && !template.missing &&
            !(template.retryAt > performance.now())) npcTypes.push(instances[0].type);
    }
    const {result: built} = queueTerrainLoad(worker, {
        ...build, edgeChanged: existing?.edge !== edge, instance: !!instance,
        worldEntity: instance?.entityIndex !== undefined, npcTypes,
    }, windowSignal);
    const staticFrames = npcTypes.map(type =>
        loadNpcModel(type, built.then(square => square.npcModels.get(type))));
    const data = await built;
    try {
        await Promise.all([uploadMaterials(data.textures, scene.textureScrolls, current), ...staticFrames]);
    } catch (error) {
        if (current()) throw error;
    }
    if (!current()) {
        if (!instance && !existing && windowCurrent()) mapManager.refreshGrid();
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
            if (square.worldViewId === undefined) registerMinimapData(renderer, square, data);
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
                mapManager.setMesh(key, square);
            }
            installed = true;
            // A selector can change while this square is still in the worker
            // and therefore absent from the renderer's batch of resident maps.
            const vars = renderer.instanceHost?.sceneryVars;
            if (vars && vars !== build.minimapVars) renderer.updateSceneryVars(build.minimapVars ?? {}, vars);
            if (!instance) loadVisibleNpcModels();
            if (!instance) renderer.onLocAnimationReady(locAnimationOverrides.values());
        }, {instance: !!instance, onQueued});
    } finally {
        WebGLMapSquare.cancelPreparedLoad(data);
        if (!installed) square?.delete(existing);
        if (!installed && !instance && !existing && windowCurrent() && !current()) mapManager.refreshGrid();
    }
}

export function queueTerrainLoad(workerPool, {
    key, scene, level, plane, variantKey, neighbors, edgeChanged, borderScenery, sceneLocUpdates,
    minimapVars, layers, assignMaterial, textureIdIndexMap, textureSize, npcTypes, smoothTerrain = false, locUpdate, residentAnimations, locSourceUpdate, instance, worldEntity, minimizeDrawCalls, allPlanes, roofCutawayGeometry,
}, signal) {
    const textures = [];
    for (const [id, data] of Object.entries(scene.textures)) {
        const textureId = Number(id);
        if (locSourceUpdate || layers.has(textureId)) continue;
        if (assignMaterial(textureId) === undefined) continue;
        textures.push([textureId, data]);
    }
    const nextLayers = new Map(textureIdIndexMap);
    const heights = new Map();
    const heightMapSquares = edgeChanged ? new Map() : null;
    const normalBorders = [];
    for (const neighbor of [scene, ...neighbors]) {
        if (!neighbor) continue;
        heights.set(neighbor.square.join(","), { planes: neighbor.planes.map(({ heights }) => ({ heights })) });
        heightMapSquares?.set(neighbor.square.join(","), {
            planes: neighbor.planes.map(({ colors, overlays, floorTextures, renderFlags }) =>
                ({ colors, overlays, floorTextures, renderFlags })),
        });
        if (neighbor === scene) continue;
        let cache = borderScenery.get(neighbor);
        if (!cache) borderScenery.set(neighbor, cache = new Map());
        const borderKey = `${key},${level}`;
        if (!cache.has(borderKey)) cache.set(borderKey, collectBorderScenery(neighbor, scene.square, level));
        const border = cache.get(borderKey);
        if (border) normalBorders.push(border);
    }
    const planes = scene.planes.slice();
    planes[level] = { ...plane, locPlacements: plane.locPlacements ?? scene.planes[level].locations };
    const scrollingLayers = new Set();
    for (const id of Object.keys(scene.textureScrolls ?? {})) {
        const layer = nextLayers.get(Number(id));
        if (layer !== undefined) scrollingLayers.add(layer);
    }
    // Use a compact key only when the core and each present neighbor have a source cache key.
    const squares = [scene, ...neighbors.filter(Boolean)].map(square => square.sourceCacheKey);
    const source = squares.every(Boolean) ? { squares, variantKey } : undefined;
    const input = {
        source, minimapVars, sceneLocUpdates, neighbors: neighbors.filter(Boolean).map(minimapSquare),
        scene: { square: scene.square, planes, types: scene.types, models: scene.models, normalBorders, smoothTerrain,
            terrainBorder: scene.terrainBorder, terrainBorderBridges: scene.terrainBorderBridges,
            terrainBorderRenderFlags: scene.terrainBorderRenderFlags, collisionDatas: scene.collisionDatas,
            animatedRoofLocs: roofCutawayGeometry && scene.locAnimations?.map(({roofTile, planeCullLevel, shape, width, length}) =>
                ({roofTile, planeCullLevel, shape, width, length})) },
        level, layers: nextLayers, heights, heightMapSquares, textures, textureSize, scrollingLayers, npcTypes, locUpdate, residentAnimations, locSourceUpdate, instance, worldEntity, minimizeDrawCalls, allPlanes, roofCutawayGeometry,
    };
    return { input, result: loadMap(() => workerPool.queueLoad("terrain", input, signal), signal) };
}

function minimapSquare({square, size, planes}) {
    return {square, size, planes: planes.map(({colors, overlays, renderFlags, underlayCorners, minimapLocs, locPlacements, locations}) =>
        ({colors, overlays, renderFlags, underlayCorners, minimapLocs: minimapLocs ?? locPlacements ?? locations}))};
}

const neighborOffsets = [[1, 0], [0, 1], [1, 1], [-1, 0], [0, -1], [-1, 1], [1, -1], [-1, -1]];

export function mapNeighbors([mx, mz], sources) {
    return neighborOffsets.map(([dx, dz]) => sources.get(`${mx + dx},${mz + dz}`));
}

export function needsBorderUpdate(source, mesh, incoming) {
    return mesh.borderRevisions.length !== 0 && mapNeighbors(source.square, incoming).some((neighbor, index) =>
        neighbor && mesh.borderRevisions[index] !== (neighbor.locRevision ?? 0));
}
