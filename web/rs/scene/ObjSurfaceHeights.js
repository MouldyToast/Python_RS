// Heights of static loc models that support the ground item layer, as in TSPS.
const MAP_SIZE = 64;

export function setObjSurfaceHeight(heights, level, x, z, height) {
    const size = heights?.[level] ? Math.sqrt(heights[level].length) : MAP_SIZE;
    if (x < 0 || z < 0 || x >= size || z >= size || height <= 0) return;
    const grid = heights[level];
    const index = x * size + z;
    grid[index] = Math.max(grid[index], height);
}

export function createObjSurfaceHeights(size = MAP_SIZE) {
    return Array.from({length: 4}, () => new Int16Array(size * size));
}

export function isObjSurface(shape) {
    // Only game objects join SceneTile.locs. Walls, wall decorations and
    // floor decorations use their own slots.
    return shape >= 9 && shape !== 22;
}

export function collectObjSurfaceHeights(scene) {
    if (scene.objSurfaceHeights) return scene.objSurfaceHeights;
    const heights = createObjSurfaceHeights();
    const modelHeights = new Map();
    for (const [level, plane] of scene.planes.entries()) {
        for (const [id, x, z, shape, rotation, models] of plane.locations) {
            const type = scene.types[id];
            if (!type?.supportItems || type.multiloc || (type.seqId != null && type.seqId >= 0) || !isObjSurface(shape)) continue;
            const scale = type.resize[1], offset = type.offset[1];
            let height = 0;
            for (const modelId of models ?? []) {
                let minY = modelHeights.get(modelId);
                if (minY === undefined) {
                    const vertices = scene.models[modelId]?.vertices ?? [];
                    minY = 0;
                    for (let i = 1; i < vertices.length; i += 3) minY = Math.min(minY, vertices[i]);
                    modelHeights.set(modelId, minY);
                }
                height = Math.max(height, -Math.trunc(minY * scale / 128) - offset);
            }
            const width = shape === 10 || shape === 11 ? (rotation & 1 ? type.length : type.width) : 1;
            const depth = shape === 10 || shape === 11 ? (rotation & 1 ? type.width : type.length) : 1;
            for (let dx = 0; dx < width; dx++) {
                for (let dz = 0; dz < depth; dz++) setObjSurfaceHeight(heights, level, x + dx, z + dz, height);
            }
        }
    }
    return heights;
}

export function objSurfaceHeightAt(heights, level, x, z) {
    const size = heights?.[level] ? Math.sqrt(heights[level].length) : MAP_SIZE;
    if (x < 0 || z < 0 || x >= size || z >= size) return 0;
    return heights?.[level]?.[x * size + z] ?? 0;
}
