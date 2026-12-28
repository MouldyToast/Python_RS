export function scenerySharesNormals(type, shape) {
    return type.mergeNormals && !type.multiloc && type.seqId == null && (shape < 4 || shape >= 9);
}

// TSPS decodeLocs excludes the outermost tile of the six-tile border.
const SCENE_BORDER = 6;
export function isInSceneLocBorder(x, z) {
    return x > -SCENE_BORDER && z > -SCENE_BORDER &&
        x < 63 + SCENE_BORDER && z < 63 + SCENE_BORDER &&
        (x < 0 || z < 0 || x >= 64 || z >= 64);
}

export function collectBorderScenery(neighbor, [mx, mz], level) {
    const dx = (neighbor.square[0] - mx) * 64;
    const dz = (neighbor.square[1] - mz) * 64;
    const locations = [], types = {}, models = {};
    for (let plane = Math.max(0, level - 1); plane <= Math.min(3, level + 2); plane++) {
        for (const [id, x, z, shape, rotation, modelIds] of neighbor.planes[plane]?.locations ?? []) {
            const type = neighbor.types[id];
            if (!scenerySharesNormals(type, shape)) continue;
            const tx = x + dx, tz = z + dz;
            const width = shape === 10 || shape === 11 ? (rotation & 1 ? type.length : type.width) : 1;
            const length = shape === 10 || shape === 11 ? (rotation & 1 ? type.width : type.length) : 1;
            if (tx >= 64 + SCENE_BORDER || tz >= 64 + SCENE_BORDER ||
                tx + width <= -SCENE_BORDER || tz + length <= -SCENE_BORDER) continue;
            locations.push([id, tx, tz, shape, rotation, modelIds, id, plane]);
            types[id] = type;
            for (const model of modelIds) models[model] = neighbor.models[model];
        }
    }
    return locations.length ? { locations, types, models } : null;
}
