// Only ordinary low-detail decorations can replace plain ground. Require a
// single upward-facing sheet, with the same four 3D boundary edges as the tile.
// An area or bounding-box test alone would admit overlapping faces and holes.
export function coversGround(model, sceneHeight, x, z, height) {
    const {verticesX: xs, verticesY: ys, verticesZ: zs, contourVerticesY, faceCount} = model;
    const edges = new Set();
    const stride = model.verticesCount;
    let area = 0;
    for (let i = 0; i < faceCount; i++) {
        if (model.faceColors3[i] === -2 || model.faceAlphas?.[i] || (model.faceTextures?.[i] ?? -1) !== -1 ||
            model.faceRenderTypes?.[i]) return false;
        const a = model.indices1[i], b = model.indices2[i], c = model.indices3[i];
        const cross = (xs[b] - xs[a]) * (zs[c] - zs[a]) - (zs[b] - zs[a]) * (xs[c] - xs[a]);
        if (cross <= 0) return false;
        area += cross;
        for (const v of [a, b, c]) {
            if (Math.abs(xs[v]) > 64 || Math.abs(zs[v]) > 64 || ys[v] < -1 || ys[v] > 0) return false;
            const w = v === a ? b : v === b ? c : a;
            if (edges.has(v * stride + w)) return false;
            if (!edges.delete(w * stride + v)) edges.add(v * stride + w);
        }
    }
    if (area !== 2 * 128 * 128 || edges.size !== 4) return false;
    const corners = new Set();
    for (const edge of edges) {
        const v = Math.floor(edge / stride), w = edge % stride;
        if (Math.abs(xs[v]) !== 64 || Math.abs(zs[v]) !== 64 || ys[v] !== 0 ||
            (xs[v] !== xs[w] && zs[v] !== zs[w])) return false;
        const u = x + Number(xs[v] > 0), t = z + Number(zs[v] > 0);
        if (sceneHeight + (contourVerticesY ?? ys)[v] !== -128 * height(u, t, 0)) return false;
        corners.add(u * 65 + t);
    }
    return corners.size === 4;
}

export function plainGround(scene, x, z, type) {
    const tile = x * 64 + z, ground = scene.planes[0];
    return type.contourGround && !type.contourLimit && type.width === 1 && type.length === 1 &&
        type.interactive === false && !type.multiloc && !type.actions?.some(Boolean) &&
        ground.colors?.[tile] != null && !ground.overlays?.[tile] && ground.floorTextures?.[tile] == null &&
        !scene.planes.some(plane => plane.renderFlags?.[tile]);
}

// The same native command must survive the normal area, frustum and LOD
// filters before its alternative index range can be used.
export function floorCoverage(commands) {
    let covers;
    for (const entry of commands) {
        const cover = (entry.native ?? entry).floorCover;
        if (cover) (covers ??= new Map()).set(cover.chunk, cover);
    }
    return covers;
}

export function addUncoveredTerrain(range, covers, indices) {
    if (!covers || range.batchKey !== 0 || !range.tileStarts) return;
    const [x, z] = range.chunk;
    const cover = covers.get(x * 8 + (z >> 3));
    if (!cover) return;
    const starts = range.tileStarts;
    const tiles = new Set(cover.tiles);
    for (const tile of tiles) if (starts[tile + 1] - starts[tile] !== 6) return;
    const start = indices.length;
    for (let i = 0; i < 64; i++) {
        if (!tiles.has(i)) indices.appendRebased(indices.view(starts[i], starts[i + 1]), 0);
    }
    range.uncovered = {offset: start * 4, elements: indices.length - start, chunk: cover.chunk, key: cover.key};
}
