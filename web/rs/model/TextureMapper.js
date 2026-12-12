const seamEdges = [[1, 0], [2, 1], [0, 2], [0, 1], [1, 2], [2, 0]];

// SD triangle projection from TSPS TextureMapper. Coordinates belong to the
// lit model's face order and stay fixed when its vertices are animated.
export function computeTextureCoords(model) {
    if (!model.faceTextures) return;
    const {verticesX, verticesY, verticesZ} = model;
    const uvs = new Float32Array(model.faceCount * 6).fill(NaN);
    const delta = (vertex, origin) => [
        verticesX[vertex] - verticesX[origin],
        verticesY[vertex] - verticesY[origin],
        verticesZ[vertex] - verticesZ[origin],
    ];
    const cross = (a, b) => [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ];
    const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    for (let face = 0; face < model.faceCount; face++) {
        if (model.faceTextures[face] === -1) continue;
        const indices = [model.indices1[face], model.indices2[face], model.indices3[face]];
        const coord = model.textureCoords?.[face] ?? -1;
        const offset = face * 6;
        if (coord === -1) {
            uvs.set([0, 0, 1, 0, 0, 1], offset);
            continue;
        }
        const mapping = coord & 255;
        if (model.textureRenderTypes[mapping] !== 0) continue;
        const p = model.textureMappingP[mapping] & 65535;
        const pm = delta(model.textureMappingM[mapping] & 65535, p);
        const pn = delta(model.textureMappingN[mapping] & 65535, p);
        const normal = cross(pm, pn);
        const uAxis = cross(pn, normal);
        const vAxis = cross(pm, normal);
        const uScale = 1 / dot(uAxis, pm);
        const vScale = 1 / dot(vAxis, pn);
        if (!Number.isFinite(uScale) || !Number.isFinite(vScale)) continue;
        const points = indices.map(vertex => delta(vertex, p));
        const us = points.map(point => dot(uAxis, point) * uScale);
        for (const [first, second] of seamEdges) {
            const span = us[first] - us[second];
            if (span > 0.99 && span < 1.1) us[first] = 1;
        }
        for (let corner = 0; corner < 3; corner++) {
            uvs[offset + corner * 2] = us[corner];
            uvs[offset + corner * 2 + 1] = dot(vAxis, points[corner]) * vScale;
        }
    }
    return uvs;
}

export function textureCoordinates(vertices, face, mapping, mirrored) {
    const [p, m, n] = mapping.map(index => vertices.slice(index * 3, index * 3 + 3));
    const axisU = m.map((value, axis) => value - p[axis]);
    const axisV = n.map((value, axis) => value - p[axis]);
    const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    const uu = dot(axisU, axisU), vv = dot(axisV, axisV), uv = dot(axisU, axisV);
    const det = uu * vv - uv * uv;
    if (!det) return [[0, 0], [1, 0], [0, 1]];
    const coordinates = face.map(offset => {
        const delta = p.map((value, axis) => vertices[offset + axis] - value);
        const du = dot(axisU, delta), dv = dot(axisV, delta);
        return [(du * vv - dv * uv) / det, (dv * uu - du * uv) / det];
    });
    // Mirroring reverses cache face order. Keep that order for seam corrections
    // while retaining the coordinates at the corresponding rendered vertices.
    for (const [first, second] of seamEdges) {
        const a = mirrored ? 2 - first : first;
        const b = mirrored ? 2 - second : second;
        const span = coordinates[a][0] - coordinates[b][0];
        if (span > 0.99 && span < 1.1) coordinates[a][0] = 1;
    }
    return coordinates;
}
