export function usesNpcPriorityPass(type) {
    return type === 6011;
}

// The actor buffer contains unindexed triangles with nine floats per vertex.
// Only the opaque range participates in the tray/lizard painter pass.
export function getNpcPriorityGeometry(vertices, opaqueEnd) {
    const faces = [];
    for (let i = 0; i < opaqueEnd; i += 27) {
        const material = vertices[i + 8];
        faces.push({
            first: i / 9,
            priority: Math.floor((material - Math.floor(material)) * 8),
            x: vertices[i] + vertices[i + 9] + vertices[i + 18],
            y: vertices[i + 1] + vertices[i + 10] + vertices[i + 19],
            z: vertices[i + 2] + vertices[i + 11] + vertices[i + 20],
        });
    }
    return {faces};
}

export function getPainterIndices(geometry, matrix, heading) {
    // Clip W grows away from the eye. Rotate the camera's forward vector
    // into model space using the same facing transform as the actor shader.
    const cos = Math.cos(heading), sin = Math.sin(heading);
    const x = matrix[3] * cos + matrix[11] * sin;
    const y = matrix[7];
    const z = matrix[11] * cos - matrix[3] * sin;
    if (geometry.x === x && geometry.y === y && geometry.z === z) return geometry.indices;
    const ordered = geometry.faces.map(face => ({
        face, depth: face.x * x + face.y * y + face.z * z,
    }));
    ordered.sort((a, b) => a.face.priority - b.face.priority || b.depth - a.depth);
    const indices = new Uint32Array(ordered.length * 3);
    for (let i = 0; i < ordered.length; i++) {
        const first = ordered[i].face.first;
        indices.set([first, first + 1, first + 2], i * 3);
    }
    Object.assign(geometry, {x, y, z, indices});
    return indices;
}

export function drawNpcPriorityPass(gl, count) {
    gl.enable(gl.BLEND);
    gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    try {
        gl.depthMask(false);
        gl.drawElements(gl.TRIANGLES, count, gl.UNSIGNED_INT, 0);
        gl.depthMask(true);
        gl.colorMask(false, false, false, false);
        gl.drawElements(gl.TRIANGLES, count, gl.UNSIGNED_INT, 0);
    } finally {
        gl.colorMask(true, true, true, true);
        gl.depthMask(true);
        gl.disable(gl.BLEND);
    }
}
