import { collectBorderScenery } from "../../rs/scene/SceneNormals.js";

// Isolate the queued job from live selector, placement, NPC and material changes.
export function snapshotMapInput(input) {
    return structuredClone(input);
}

export function createTerrainInput({
    key, scene, level, plane, farOnly, variantKey, neighbors, edgeChanged, borderScenery, sceneLocUpdates,
    minimapVars, reuseMinimapTerrain, layers, assignMaterial, textureIdIndexMap, textureSize, npcTypes, smoothTerrain = false, locUpdate, residentAnimations, locSourceUpdate, instance, worldEntity, overrideRenderPos, minimapOnly, minimizeDrawCalls, allPlanes, hdMaterials, roofCutawayGeometry,
}) {
    const textures = [];
    for (const [id, data] of Object.entries(scene.textures)) {
        const textureId = Number(id);
        if (locSourceUpdate || ((locUpdate || instance) && layers.has(textureId))) continue;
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
    return {
        source, farOnly, minimapVars, reuseMinimapTerrain, sceneLocUpdates, neighbors: neighbors.filter(Boolean).map(minimapSquare),
        scene: { square: scene.square, size: scene.size, planes, types: scene.types, models: scene.models, objSurfaceHeights: scene.objSurfaceHeights, normalBorders, smoothTerrain,
            terrainBorder: scene.terrainBorder, terrainBorderBridges: scene.terrainBorderBridges,
            terrainBorderRenderFlags: scene.terrainBorderRenderFlags, collisionDatas: scene.collisionDatas,
            animatedRoofLocs: roofCutawayGeometry && scene.locAnimations?.map(({roofTile, planeCullLevel, shape, width, length}) =>
                ({roofTile, planeCullLevel, shape, width, length})) },
        level, layers: nextLayers, heights, heightMapSquares, textures, loadedTextureIds: new Set(layers?.keys()),
        textureSize, scrollingLayers, npcTypes, locUpdate, residentAnimations, locSourceUpdate, instance, worldEntity, overrideRenderPos, minimapOnly, minimizeDrawCalls, allPlanes, hdMaterials, roofCutawayGeometry,
    };
}

export function minimapSquare({square, size, planes}) {
    return {square, size, planes: planes.map(({colors, overlays, renderFlags, underlayCorners, minimapLocs, locPlacements, locations}) =>
        ({colors, overlays, renderFlags, underlayCorners, minimapLocs: minimapLocs ?? locPlacements ?? locations}))};
}

const neighborOffsets = [[1, 0], [0, 1], [1, 1], [-1, 0], [0, -1], [-1, 1], [1, -1], [-1, -1]];

export function mapNeighbors([mx, mz], sources) {
    return neighborOffsets.map(([dx, dz]) => sources.get(`${mx + dx},${mz + dz}`));
}
