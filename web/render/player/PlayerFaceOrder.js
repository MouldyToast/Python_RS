const f32 = Math.fround;

// ModelUploader uses the raw transparency byte, including animated alpha.
// The legacy 256-based opacity conversion loses the first translucent step.
export function playerFaceTransparency(mesh, face) {
    return (mesh.faceAlphas?.[face] ?? (255 - (mesh.faceOpacities?.[face] ?? 255))) & 255;
}

// RuneLite 1.13.10 ModelUploader.uploadSortedModel. Use the original cache
// priorities for every player, independently of equipment and action.
// Keep the same triangle order (and hidden-face gaps) as actorGeometry.
export function playerFaces(meshes) {
    const xyz = [], triangles = [], priorities = [];
    let hasAlpha = false;
    let height = 0, bottom = 0, radialSquared = 0, faceCount = 0;
    for (const mesh of meshes) {
        const base = xyz.length / 3;
        for (let i = 0; i < mesh.vertices.length; i += 3) {
            const x = mesh.vertices[i], y = -mesh.vertices[i + 1], z = mesh.vertices[i + 2];
            xyz.push(x, y, z);
            height = Math.max(height, y);
            bottom = Math.max(bottom, -y);
            radialSquared = Math.max(radialSquared, f32(f32(x * x) + f32(z * z)));
        }
        for (let i = 0; i < mesh.faces.length; i += 4) {
            // ModelUploader caps the source range before excluding hidden faces.
            if (faceCount++ >= 8192) break;
            const face = i / 4;
            if (mesh.hiddenFaces?.[face]) continue;
            hasAlpha ||= playerFaceTransparency(mesh, face) !== 0;
            triangles.push(base + mesh.faces[i], base + mesh.faces[i + 1], base + mesh.faces[i + 2]);
            priorities.push(mesh.facePriorities?.[face] ?? mesh.priority ?? 0);
        }
    }
    const positions = Float32Array.from(xyz), corners = Uint32Array.from(triangles), priority = Uint8Array.from(priorities);
    // fq.wv computes the cylinder once per pose, before orientation.
    const horizontal = Math.ceil(Math.sqrt(radialSquared));
    const radius = Math.ceil(Math.sqrt(horizontal ** 2 + Math.ceil(height) ** 2));
    const diameter = radius + Math.ceil(Math.sqrt(horizontal ** 2 + Math.ceil(bottom) ** 2));
    const bytes = positions.byteLength + corners.byteLength + priority.byteLength;
    return {positions, corners, priority, hasAlpha, radius, diameter, bytes};
}

// Perspective.SINEF/COSINEF use this rounded unit. The browser's heading
// has the opposite sign. Share the float pair with both shader passes.
export function playerFacing(heading) {
    const orientation = Math.round(-heading * 1024 / Math.PI) & 2047;
    const angle = orientation * 0.0030679615;
    return {cos: f32(Math.cos(angle)), sin: -f32(Math.sin(angle))};
}

// ei.project -> vp.dj -> vp.aw. The injected bytecode adds translation
// last on all three axes. Project in fine units before viewport scaling.
function project(view, row, x, y, z) {
    const xy = f32(f32(view[row] * x) + f32(view[row + 4] * y));
    return f32(f32(xy + f32(view[row + 8] * z)) + view[row + 12] * 128);
}

export function playerFaceOrder(faces, modelView, {cos, sin}, x, y, z) {
    const {positions, corners, priority, radius, diameter} = faces;
    if (diameter >= 6000) return new Uint32Array(0);
    const projected = new Float32Array(positions.length);
    x = f32(x * 128);
    y = f32(y * 128);
    z = f32(z * 128);
    const zero = Math.trunc(project(modelView, 2, x, y, z));
    for (let i = 0; i < positions.length; i += 3) {
        const vx = positions[i], vz = positions[i + 2];
        const dx = f32(x + f32(f32(vx * cos) - f32(vz * sin)));
        const dy = f32(y + positions[i + 1]);
        const dz = f32(z + f32(f32(vx * sin) + f32(vz * cos)));
        const w = project(modelView, 2, dx, dy, dz);
        if (w >= 50) {
            projected[i] = project(modelView, 0, dx, dy, dz) / w;
            // Cache and screen Y point down, WebGL view Y points up.
            projected[i + 1] = -project(modelView, 1, dx, dy, dz) / w;
        } else {
            projected[i] = -5000;
        }
        projected[i + 2] = Math.trunc(w) - zero;
    }

    const depth = new Int32Array(priority.length);
    const visible = [];
    let min = Infinity, max = -Infinity;
    for (let f = 0; f < priority.length; f++) {
        const a = corners[f * 3] * 3, b = corners[f * 3 + 1] * 3, d = corners[f * 3 + 2] * 3;
        const p = projected;
        // Near-clipped faces are left to GL. Culled faces must not contribute
        // to the averages that place priorities 10 and 11.
        if (p[a] !== -5000 && p[b] !== -5000 && p[d] !== -5000 &&
            f32(f32(p[a] - p[b]) * f32(p[d + 1] - p[b + 1])) <=
            f32(f32(p[d] - p[b]) * f32(p[a + 1] - p[b + 1]))) continue;
        const bucket = radius + Math.trunc((p[a + 2] + p[b + 2] + p[d + 2]) / 3);
        depth[f] = bucket;
        min = Math.min(min, bucket);
        max = Math.max(max, bucket);
        visible.push(f);
    }
    if (!visible.length) return new Uint32Array(0);
    // ModelUploader's depth buckets, bounded by the visible range. Prepend
    // backwards so equal depths retain source order. Zero ends each list.
    const heads = new Uint16Array(max - min + 1);
    const links = new Uint16Array(priority.length);
    for (let i = visible.length - 1; i >= 0; i--) {
        const f = visible[i], bucket = depth[f] - min;
        links[f] = heads[bucket];
        heads[bucket] = f + 1;
    }
    const groups = Array.from({length: 12}, () => []);
    const sums = new Int32Array(10);
    for (let bucket = max; bucket >= min; bucket--) {
        for (let f = heads[bucket - min] - 1; f >= 0; f = links[f] - 1) {
            const band = priority[f];
            groups[band].push(f);
            if (band < 10) sums[band] += bucket;
        }
    }
    // An empty threshold is bucket zero, so a special face at zero must wait.
    function average(a, b) {
        const count = groups[a].length + groups[b].length;
        return count ? Math.trunc((sums[a] + sums[b]) / count) : 0;
    }
    const result = new Uint32Array(visible.length * 3);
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
    return result;
}
