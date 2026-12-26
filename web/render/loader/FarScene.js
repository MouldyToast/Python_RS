// Tile offsets address the full-detail index stream in x-major chunk order.
export function addFarTerrainChunk(range, plane, flags, occupied, floor, indices, output) {
    const [cx, cz] = range.chunk;
    const starts = range.tileStarts;
    const simple = new Uint8Array(16);
    const tileAt = (x, z) => (cx + x) * 64 + cz + z;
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
            if (starts[cell + 1] - starts[cell] !== 6 || occupied[tile] || (flags?.[tile] & 10) ||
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
                for (let v = starts[cell]; v < starts[cell + 1]; v++) output.push(indices[v]);
            }
            continue;
        }
        const vertex = (dx, dz) => indices[sample(x, z, dx, dz)];
        const ring = [vertex(0, 0)];
        if (!z || !simple[patch - 1]) ring.push(vertex(1, 0));
        ring.push(vertex(2, 0));
        if (x === 6 || !simple[patch + 4]) ring.push(vertex(2, 1));
        ring.push(vertex(2, 2));
        if (z === 6 || !simple[patch + 1]) ring.push(vertex(1, 2));
        ring.push(vertex(0, 2));
        if (!x || !simple[patch - 4]) ring.push(vertex(0, 1));
        const center = vertex(1, 1);
        for (let i = 0; i < ring.length; i++) output.push(center, ring[i], ring[(i + 1) % ring.length]);
    }
}

// Weld by position because material seams can duplicate a model vertex.
function isClosedMesh(vertices, faces, hidden) {
    const edges = new Map();
    const ids = new Map();
    const welded = vertices.map(point => {
        const key = point.join(",");
        if (!ids.has(key)) ids.set(key, ids.size);
        return ids.get(key);
    });
    for (let i = 0; i < faces.length; i += 4) {
        if (hidden.has(i / 4)) continue;
        for (let corner = 0; corner < 3; corner++) {
            const a = welded[faces[i + corner]], b = welded[faces[i + (corner + 1) % 3]];
            if (a === b) continue;
            const key = Math.min(a, b) * vertices.length + Math.max(a, b);
            edges.set(key, (edges.get(key) ?? 0) + 1);
        }
    }
    return edges.size > 0 && [...edges.values()].every(count => count === 2);
}

export function farFaceHasArea(a, b, c) {
    const ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2];
    const vx = c[0] - a[0], vy = c[1] - a[1], vz = c[2] - a[2];
    return ux * vy !== uy * vx || uy * vz !== uz * vy || uz * vx !== ux * vz;
}

export function simplifyFarModel(part, origin) {
    const {mesh, points, contouredY} = part;
    if (contouredY || (mesh.faceCount ?? mesh.faces.length / 4) < 4) return part;
    const vertices = [];
    const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
    // Restore model-local cache units before assigning 32-unit cells.
    for (let i = 0; i < points.length; i += 3) {
        const point = [(points[i] - origin[0]) * 128, (origin[1] - points[i + 1]) * 128,
            (points[i + 2] - origin[2]) * 128];
        vertices.push(point);
        for (let axis = 0; axis < 3; axis++) {
            min[axis] = Math.min(min[axis], point[axis]);
            max[axis] = Math.max(max[axis], point[axis]);
        }
    }
    const groups = new Map();
    for (const [i, point] of vertices.entries()) {
        if (point.some((value, axis) => value === min[axis] || value === max[axis])) continue;
        const key = point.map(v => Math.floor(v / 32)).join(",");
        if (!groups.has(key)) groups.set(key, []);
        groups.get(key).push(i);
    }
    if (![...groups.values()].some(group => group.length > 1)) return part;
    const hidden = new Set(part.hidden);
    const faces = mesh.faces ?? [];
    if (!mesh.faces) {
        for (let f = 0; f < mesh.faceCount; f++) {
            faces.push(mesh.indices1[f], mesh.indices2[f], mesh.indices3[f], mesh.faceColors[f]);
            if (mesh.faceColors3[f] === -2) hidden.add(f);
        }
    } else {
        for (let i = 0; i < faces.length / 4; i++) if (mesh.hiddenFaces?.[i]) hidden.add(i);
    }
    if (!isClosedMesh(vertices, faces, hidden)) return part;
    const reduced = points.slice();
    for (const group of groups.values()) {
        if (group.length < 2) continue;
        for (let axis = 0; axis < 3; axis++) {
            const mean = Math.round(group.reduce((sum, i) => sum + vertices[i][axis], 0) / group.length);
            for (const i of group) {
                vertices[i][axis] = mean;
                reduced[i * 3 + axis] = origin[axis] + mean / (axis === 1 ? -128 : 128);
            }
        }
    }
    for (let i = 0; i < faces.length; i += 4) {
        if (!farFaceHasArea(vertices[faces[i]], vertices[faces[i+1]], vertices[faces[i+2]])) hidden.add(i / 4);
    }
    if (faces.length / 4 - hidden.size < 4 || !isClosedMesh(vertices, faces, hidden)) return part;
    return {...part, points: reduced, hidden};
}
