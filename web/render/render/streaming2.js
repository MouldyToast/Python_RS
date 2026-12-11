import { collectBorderScenery } from "../../rs/scene/SceneNormals.js";
import { loadMap } from "../../game/MapManager.js";

export function queueLoadMap(workerPool, {
    key, scene, level, plane, variantKey, neighbors, edgeChanged, borderScenery,
    layers, assignMaterial, textureIdIndexMap, textureSize, npcTypes, smoothTerrain = false, locUpdate, residentAnimations, locSourceUpdate, instance,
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
        source,
        scene: { square: scene.square, planes, types: scene.types, models: scene.models, normalBorders, smoothTerrain },
        level, layers: nextLayers, heights, heightMapSquares, textures, textureSize, scrollingLayers, npcTypes, locUpdate, residentAnimations, locSourceUpdate, instance,
    };
    return { input, result: loadMap(() => workerPool.queueLoad("terrain", input, signal), signal) };
}
