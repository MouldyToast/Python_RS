// RuneLite 1.13.10 ModelUploader.uploadSortedModel. Use the original cache
// priorities before the ordinary equipment shader reduces them to eight bands.
// Keep the same triangle order (and hidden-face gaps) as actorGeometry.
export function playerFaces(meshes) {
    const xyz = [], triangles = [], priorities = [];
    let hasAlpha = false;
    for (const mesh of meshes) {
        const base = xyz.length / 3;
        for (let i = 0; i < mesh.vertices.length; i += 3) {
            xyz.push(mesh.vertices[i], -mesh.vertices[i + 1], mesh.vertices[i + 2]);
        }
        for (let i = 0; i < mesh.faces.length; i += 4) {
            const face = i / 4;
            if (mesh.hiddenFaces?.[face]) continue;
            hasAlpha ||= mesh.faceOpacities?.[face] < 255;
            triangles.push(base + mesh.faces[i], base + mesh.faces[i + 1], base + mesh.faces[i + 2]);
            priorities.push(mesh.facePriorities?.[face] ?? mesh.priority ?? 0);
        }
    }
    const positions = Float32Array.from(xyz), corners = Uint32Array.from(triangles), priority = Uint8Array.from(priorities);
    return {positions, corners, priority, hasAlpha, bytes: positions.byteLength + corners.byteLength + priority.byteLength};
}

// Coordinates are in the actor's own world view. The deck matrix already
// includes the boat's position, orientation and idle movement.
export function playerFaceOrder({positions, corners, priority}, matrix, heading, x, y, z) {
    const c = Math.cos(heading), s = Math.sin(heading);
    const projected = new Float32Array(positions.length);
    const f32 = Math.fround;
    // Match Java float operations at depth bucket boundaries and edge-on faces.
    function project(row, a, b, d) {
        const xy = f32(f32(matrix[row] * a) + f32(matrix[row + 4] * b));
        const xyz = f32(xy + f32(matrix[row + 8] * d));
        return f32(xyz + matrix[row + 12] * 128);
    }
    x *= 128;
    y *= 128;
    z *= 128;
    const zero = Math.trunc(project(3, x, y, z));
    for (let i = 0; i < positions.length; i += 3) {
        const dx = f32(x + positions[i] * c - positions[i + 2] * s);
        const dy = f32(y + positions[i + 1]);
        const dz = f32(z + positions[i] * s + positions[i + 2] * c);
        const w = project(3, dx, dy, dz);
        projected[i] = project(0, dx, dy, dz) / w;
        projected[i + 1] = project(1, dx, dy, dz) / w;
        projected[i + 2] = Math.trunc(w) - zero;
    }

    const depth = new Int32Array(priority.length);
    const groups = Array.from({length: 12}, () => []);
    const sums = new Int32Array(10);
    for (let f = 0; f < priority.length; f++) {
        const a = corners[f * 3] * 3, b = corners[f * 3 + 1] * 3, d = corners[f * 3 + 2] * 3;
        const p = projected;
        // Near-clipped faces are left to GL. Culled faces must not contribute
        // to the averages that place priorities 10 and 11.
        if (Math.min(p[a + 2], p[b + 2], p[d + 2]) + zero >= 50 &&
            f32(f32(p[a] - p[b]) * f32(p[d + 1] - p[b + 1])) >=
            f32(f32(p[d] - p[b]) * f32(p[a + 1] - p[b + 1]))) continue;
        const band = priority[f];
        depth[f] = Math.trunc((p[a + 2] + p[b + 2] + p[d + 2]) / 3);
        groups[band].push(f);
        if (band < 10) sums[band] += depth[f];
    }
    for (const faces of groups) faces.sort((a, b) => depth[b] - depth[a]);
    // Distances omit the common model radius. An empty threshold in the
    // client is zero before subtracting that radius.
    function average(a, b) {
        const count = groups[a].length + groups[b].length;
        return count ? Math.floor((sums[a] + sums[b]) / count) : -Infinity;
    }
    const result = new Uint32Array(corners.length);
    let offset = 0;
    function emit(face) {
        result[offset++] = face * 3;
        result[offset++] = face * 3 + 1;
        result[offset++] = face * 3 + 2;
    }
    // Finish priority 10 before considering priority 11, even across a tie.
    const special = groups[10].concat(groups[11]);
    let next = 0;
    function above(limit) {
        while (next < special.length && depth[special[next]] > limit) emit(special[next++]);
    }
    for (let i = 0; i < 10; i++) {
        if (i === 0) above(average(1, 2));
        if (i === 3) above(average(3, 4));
        if (i === 5) above(average(6, 8));
        for (const face of groups[i]) emit(face);
    }
    above(-Infinity);
    return result.subarray(0, offset);
}
