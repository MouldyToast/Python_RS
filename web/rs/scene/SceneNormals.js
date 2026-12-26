// Match adjacent ModelData vertices in cache units, as in TSPS Scene and ModelData.
function mergeY(part, vertex) {
    return (part.contouredY?.[vertex] ?? part.points[vertex * 3 + 1]) * 128 + part.mergeYShift;
}

function markFaces(part, matched) {
    for (let face = 0; face < part.mesh.faces.length; face += 4) {
        if (matched.has(part.mesh.faces[face]) && matched.has(part.mesh.faces[face + 1]) &&
            matched.has(part.mesh.faces[face + 2])) {
            part.hidden.add(face / 4);
        }
    }
}

function bounds(part) {
    if (part.mergeBounds) return part.mergeBounds;
    let minX = Infinity, minZ = Infinity, maxX = -Infinity, maxZ = -Infinity;
    for (let i = 0; i < part.points.length; i += 3) {
        const x = part.points[i] * 128, z = part.points[i + 2] * 128;
        minX = Math.min(minX, x);
        maxX = Math.max(maxX, x);
        minZ = Math.min(minZ, z);
        maxZ = Math.max(maxZ, z);
    }
    return part.mergeBounds = {minX, maxX, minZ, maxZ};
}

// TSPS ModelData.mergeNormals. Hash collisions share a chain and still
// require exact X, Y and Z matches. Reverse insertion preserves vertex order.
function bucket(x, z, mask) {
    const key = Math.imul(x, 0x01000193) ^ z;
    return (key ^ (key >>> 16)) & mask;
}

function indexVertices(part) {
    const counts = part.normals.counts;
    let size = 1;
    while (size < counts.length * 2) size *= 2;
    const heads = new Int32Array(size).fill(-1), next = new Int32Array(counts.length);
    for (let i = counts.length - 1; i >= 0; i--) {
        if (!counts[i]) continue;
        const key = bucket(part.points[i * 3] * 128, part.points[i * 3 + 2] * 128, size - 1);
        next[i] = heads[key];
        heads[key] = i;
    }
    return {heads, next};
}

function mergeNormals(first, second, hideOccluded) {
    const a = bounds(first), b = bounds(second);
    if (a.maxX < b.minX || a.minX > b.maxX || a.maxZ < b.minZ || a.minZ > b.maxZ) return;
    let matchedFirst, matchedSecond;
    let count = 0;
    for (let i = 0; i < first.normals.counts.length; i++) {
        if (!first.normals.counts[i]) continue;
        const x = first.points[i * 3] * 128;
        const z = first.points[i * 3 + 2] * 128;
        if (x < b.minX || x > b.maxX || z < b.minZ || z > b.maxZ) continue;
        const y = mergeY(first, i);
        const {heads, next} = second.vertexMap ??= indexVertices(second);
        for (let j = heads[bucket(x, z, heads.length - 1)]; j >= 0; j = next[j]) {
            if (x !== second.points[j * 3] * 128 || z !== second.points[j * 3 + 2] * 128 ||
                y !== mergeY(second, j)) continue;
            first.normals.add(i, second.normals, j);
            second.normals.add(j, first.normals, i);
            if (hideOccluded) {
                (matchedFirst ??= new Set()).add(i);
                (matchedSecond ??= new Set()).add(j);
            }
            count++;
        }
    }
    if (hideOccluded && count >= 3) {
        markFaces(first, matchedFirst);
        markFaces(second, matchedSecond);
    }
}

export function mergeSceneNormals(placements) {
    const tiles = new Map();
    for (const placement of placements) {
        const { x, z, level, width, length, floor } = placement;
        for (let dx = 0; dx < width; dx++) {
            for (let dz = 0; dz < length; dz++) {
                const key = `${level},${x + dx},${z + dz},${floor}`;
                if (!tiles.has(key)) tiles.set(key, []);
                tiles.get(key).push(placement);
            }
        }
    }

    for (const placement of placements) {
        const { x, z, level, width, length, floor, parts } = placement;
        const neighbors = new Map();
        const endX = x + width, endZ = z + length;
        for (let plane = level; plane <= level + Number(!floor); plane++) {
            const sameLevel = plane === level;
            for (let tx = sameLevel ? x : x - 1; tx <= endX; tx++) {
                for (let tz = z - 1; tz <= endZ; tz++) {
                    if (sameLevel && tx < endX && tz < endZ && (floor || tz >= z || tx === x)) continue;
                    for (const other of tiles.get(`${plane},${tx},${tz},${floor}`) ?? []) {
                        if (other !== placement) neighbors.set(other, sameLevel);
                    }
                }
            }
        }
        for (const [other, hide] of neighbors) {
            // A large footprint may see its neighbor from multiple occupied tiles.
            if (other.merged?.has(placement)) continue;
            (placement.merged ??= new Set()).add(other);
            for (const first of parts) {
                for (const second of other.parts) mergeNormals(first, second, hide);
            }
        }
        // The two models in a corner wall share lighting without hiding the corner.
        if (placement.corner) {
            for (const first of parts.filter(part => part.orientation >= 4)) {
                for (const second of parts.filter(part => part.orientation < 4)) mergeNormals(first, second, false);
            }
        }
    }
}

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
