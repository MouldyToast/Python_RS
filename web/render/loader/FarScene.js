import { TILE_FLAG_BRIDGE, TILE_FLAG_VIS_BELOW } from "../../game/scene/TileRenderFlags.js";

// Tile offsets address the full-detail index stream in x-major chunk order.
export function addFarTerrainChunk(range, plane, flags, occupied, floor, indices) {
    const [cx, cz] = range.chunk;
    const starts = range.tileStarts;
    const simple = new Uint8Array(16);
    const size = Math.sqrt(occupied.length);
    const tileAt = (x, z) => (cx + x) * size + cz + z;
    function sample(x, z, dx, dz) {
        const tx = x + Math.min(dx, 1), tz = z + Math.min(dz, 1);
        const start = starts[tx * 8 + tz];
        for (let i = start; i < start + 6; i++) {
            if (floor[i * 9] === cx + x + dx - 32 && floor[i * 9 + 2] === cz + z + dz - 32) return i;
        }
        return -1;
    }
    function isSimplePatch(x, z) {
        const material = plane.floorIds[tileAt(x, z)];
        const hue = (-1 - floor[starts[x * 8 + z] * 9 + 3]) >> 7;
        for (const i of [0, 1, 8, 9]) {
            const cell = x * 8 + z + i;
            const tile = tileAt(x + (i >> 3), z + (i & 1));
            if (starts[cell + 1] - starts[cell] !== 6 || occupied[tile] ||
                (flags?.[tile] & (TILE_FLAG_BRIDGE | TILE_FLAG_VIS_BELOW)) ||
                (plane.renderFlags?.[tile] & TILE_FLAG_VIS_BELOW) ||
                plane.floorIds[tile] !== material || plane.overlays[tile]?.[2] > 0) return false;
            for (let v = starts[cell]; v < starts[cell + 1]; v++) {
                const hsl = -1 - floor[v * 9 + 3];
                if (floor[v * 9 + 8] !== -1 || hsl < 0 || (hsl >> 7) !== hue) return false;
            }
        }
        const height = (dx, dz) => floor[sample(x, z, dx, dz) * 9 + 1];
        for (const edge of [0, 2]) {
            if (Math.abs(height(1, edge) - (height(0, edge) + height(2, edge)) / 2) > 16 / 128 ||
                Math.abs(height(edge, 1) - (height(edge, 0) + height(edge, 2)) / 2) > 16 / 128) return false;
        }
        return true;
    }
    for (let x = 0; x < 8; x += 2) for (let z = 0; z < 8; z += 2) {
        simple[x * 2 + z / 2] = isSimplePatch(x, z);
    }
    if (!simple.includes(1)) return;
    for (let x = 0; x < 8; x += 2) for (let z = 0; z < 8; z += 2) {
        const patch = x * 2 + z / 2;
        if (!simple[patch]) {
            for (const i of [0, 1, 8, 9]) {
                const cell = x * 8 + z + i;
                for (let v = starts[cell]; v < starts[cell + 1]; v++) indices.push(indices.get(v));
            }
            continue;
        }
        const vertex = (dx, dz) => indices.get(sample(x, z, dx, dz));
        const ring = [vertex(0, 0)];
        if (!z || !simple[patch - 1]) ring.push(vertex(1, 0));
        ring.push(vertex(2, 0));
        if (x === 6 || !simple[patch + 4]) ring.push(vertex(2, 1));
        ring.push(vertex(2, 2));
        if (z === 6 || !simple[patch + 1]) ring.push(vertex(1, 2));
        ring.push(vertex(0, 2));
        if (!x || !simple[patch - 4]) ring.push(vertex(0, 1));
        const center = vertex(1, 1);
        for (let i = 0; i < ring.length; i++) indices.push3(center, ring[i], ring[(i + 1) % ring.length]);
    }
}

function isClosedMesh(model) {
    // Weld by position for this check; cache meshes may split a shared vertex for colour/UVs.
    // Integer ids and one sorted edge array instead of "x:y:z" strings per vertex and edge: those
    // strings were a large share of the garbage a map square's build made.
    const xs = model.verticesX, ys = model.verticesY, zs = model.verticesZ;
    const order = new Int32Array(model.verticesCount);
    for (let i = 0; i < order.length; i++) order[i] = i;
    order.sort((a, b) => xs[a] - xs[b] || ys[a] - ys[b] || zs[a] - zs[b]);
    const ids = new Int32Array(order.length);
    let unique = 0;
    for (let k = 0; k < order.length; k++) {
        const v = order[k], p = order[k - 1];
        if (k > 0 && (xs[v] !== xs[p] || ys[v] !== ys[p] || zs[v] !== zs[p])) unique++;
        ids[v] = unique;
    }
    unique++;
    const edges = new Float64Array(model.faceCount * 3);
    let count = 0;
    const edge = (a, b) => {
        if (a !== b) edges[count++] = a < b ? a * unique + b : b * unique + a;
    };
    for (let f = 0; f < model.faceCount; f++) {
        if (model.faceColors3[f] === -2) continue;
        const a = ids[model.indices1[f]], b = ids[model.indices2[f]], c = ids[model.indices3[f]];
        edge(a, b);
        edge(b, c);
        edge(c, a);
    }
    if (count === 0) return false;
    // Closed: every edge is shared by exactly two faces.
    const sorted = edges.subarray(0, count).sort();
    for (let i = 0; i < count;) {
        let j = i + 1;
        while (j < count && sorted[j] === sorted[i]) j++;
        if (j - i !== 2) return false;
        i = j;
    }
    return true;
}

/** Only cluster closed, un-contoured props. Open scenery often stitches to another model. */
export function simplifyFarModel(model) {
    if (model.contourVerticesY || model.faceCount < 4 || !isClosedMesh(model)) return model;
    let minX = Infinity, minY = Infinity, minZ = Infinity, maxX = -Infinity, maxY = -Infinity, maxZ = -Infinity;
    for (let i = 0; i < (model.usedVertexCount ?? model.verticesCount); i++) {
        minX = Math.min(minX, model.verticesX[i]);
        minY = Math.min(minY, model.verticesY[i]);
        minZ = Math.min(minZ, model.verticesZ[i]);
        maxX = Math.max(maxX, model.verticesX[i]);
        maxY = Math.max(maxY, model.verticesY[i]);
        maxZ = Math.max(maxZ, model.verticesZ[i]);
    }
    const result = {...model};
    result.verticesX = model.verticesX.slice();
    result.verticesY = model.verticesY.slice();
    result.verticesZ = model.verticesZ.slice();
    const groups = new Map();
    for (let i = 0; i < model.verticesCount; i++) {
        // Closed architectural pieces can also meet at their outer planes.
        if (model.verticesX[i] === minX || model.verticesX[i] === maxX ||
            model.verticesY[i] === minY || model.verticesY[i] === maxY ||
            model.verticesZ[i] === minZ || model.verticesZ[i] === maxZ) continue;
        const key = `${Math.floor(model.verticesX[i] / 32)}:${Math.floor(model.verticesY[i] / 32)}:${Math.floor(model.verticesZ[i] / 32)}`;
        const group = groups.get(key);
        if (group) group.push(i); else groups.set(key, [i]);
    }
    for (const group of groups.values()) {
        if (group.length < 2) continue;
        for (const field of ["verticesX", "verticesY", "verticesZ"]) {
            const values = result[field];
            if (!values) continue;
            const mean = Math.round(group.reduce((sum, i) => sum + values[i], 0) / group.length);
            for (const i of group) values[i] = mean;
        }
    }
    result.faceColors3 = model.faceColors3.slice();
    let remaining = 0;
    for (let i = 0; i < model.faceCount; i++) {
        if (!farFaceHasArea(result, i)) result.faceColors3[i] = -2;
        if (result.faceColors3[i] !== -2) remaining++;
    }
    // Reject a collapse that opens the prop or joins unrelated parts of its surface.
    return remaining >= 4 && isClosedMesh(result) ? result : model;
}

export function farFaceHasArea(model, face) {
    const a = model.indices1[face], b = model.indices2[face], c = model.indices3[face];
    const y = model.contourVerticesY ?? model.verticesY;
    const ux = model.verticesX[b] - model.verticesX[a], uy = y[b] - y[a], uz = model.verticesZ[b] - model.verticesZ[a];
    const vx = model.verticesX[c] - model.verticesX[a], vy = y[c] - y[a], vz = model.verticesZ[c] - model.verticesZ[a];
    return ux * vy !== uy * vx || uy * vz !== uz * vy || uz * vx !== ux * vz;
}
