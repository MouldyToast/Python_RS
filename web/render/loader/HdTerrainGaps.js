import { TILE_FACES } from "../../floor.js";

// TSPS emits black geometry for hidden ground faces and empty ground tiles.
export function addHdTerrainGapTile(vertices, x, z, heights, hiddenFaces) {
    const [sw, se, ne, nw] = heights;
    for (const face of hiddenFaces) {
        for (const [index, [u, v]] of face.corners.entries()) {
            const [s, t] = face.samples[index];
            const height = (sw * (1 - s) + se * s) * (1 - t) + (nw * (1 - s) + ne * s) * t;
            vertices.push(x + u - 32, height - 1.5, z + v - 32, 0, 0, 0, u, v, -1);
        }
    }
}

export function terrainGapFaces(shape, rotation, faces, hasVisibleFloor) {
    if (shape > 0) return faces;
    return hasVisibleFloor ? [] : TILE_FACES[0][rotation];
}
