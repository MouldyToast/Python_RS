// Tile topology and surface samples follow SceneTileModel. See LICENSE-cache-model-reader.
const CORNERS = [
    [0, 0], [0.5, 0], [1, 0], [1, 0.5], [1, 1], [0.5, 1], [0, 1], [0, 0.5],
    [0.5, 0.25], [0.75, 0.5], [0.5, 0.75], [0.25, 0.5],
    [0.25, 0.25], [0.75, 0.25], [0.75, 0.75], [0.25, 0.75],
];

// Inset vertices inherit the height and shade of the corresponding edge midpoint or corner.
const SURFACE_SAMPLES = [...CORNERS.slice(0, 8), ...[1, 3, 5, 7, 0, 2, 4, 6].map(index => CORNERS[index])];

const SHAPE_VERTICES = [
    [0, 2, 4, 6], [0, 2, 4, 6], [0, 2, 4, 6],
    [0, 2, 4, 6, 5], [0, 2, 4, 6, 5], [0, 2, 4, 6, 5], [0, 2, 4, 6, 5],
    [0, 2, 4, 6, 1, 5], [0, 2, 4, 6, 1, 7], [0, 2, 4, 6, 1, 7],
    [0, 2, 4, 6, 10, 11], [0, 2, 4, 6, 10, 11], [0, 2, 4, 6, 12, 13],
];

// Each face lists its material (0 underlay, 1 overlay), followed by three vertex indices.
const SHAPE_FACES = [
    [0, 1, 2, 3, 0, 0, 1, 3],
    [1, 1, 2, 3, 1, 0, 1, 3],
    [0, 1, 2, 3, 1, 0, 1, 3],
    [0, 0, 1, 2, 0, 0, 2, 4, 1, 0, 4, 3],
    [0, 0, 1, 4, 0, 0, 4, 3, 1, 1, 2, 4],
    [0, 0, 4, 3, 1, 0, 1, 2, 1, 0, 2, 4],
    [0, 1, 2, 4, 1, 0, 1, 4, 1, 0, 4, 3],
    [0, 4, 1, 2, 0, 4, 2, 5, 1, 0, 4, 5, 1, 0, 5, 3],
    [0, 4, 1, 2, 0, 4, 2, 3, 0, 4, 3, 5, 1, 0, 4, 5],
    [0, 0, 4, 5, 1, 4, 1, 2, 1, 4, 2, 3, 1, 4, 3, 5],
    [0, 0, 1, 5, 0, 1, 4, 5, 0, 1, 2, 4, 1, 0, 5, 3, 1, 5, 4, 3, 1, 4, 2, 3],
    [1, 0, 1, 5, 1, 1, 4, 5, 1, 1, 2, 4, 0, 0, 5, 3, 0, 5, 4, 3, 0, 4, 2, 3],
    [1, 0, 5, 4, 1, 0, 1, 5, 0, 0, 4, 3, 0, 4, 5, 3, 0, 5, 2, 3, 0, 1, 2, 5],
];

function rotateExtraVertex(index, rotation) {
    if (index < 8) return (index - 2 * rotation) & 7;
    const group = index < 12 ? 8 : 12;
    return group + ((index - group - rotation) & 3);
}

export const TILE_FACES = SHAPE_VERTICES.map((vertices, shape) => (
    Array.from({ length: 4 }, (_, rotation) => {
        const faces = SHAPE_FACES[shape];
        const triangles = [];
        for (let i = 0; i < faces.length; i += 4) {
            const indices = faces.slice(i + 1, i + 4).map(index => {
                if (index < 4) return vertices[(index - rotation) & 3];
                return rotateExtraVertex(vertices[index], rotation);
            });
            triangles.push({
                overlay: Boolean(faces[i]),
                corners: indices.map(index => CORNERS[index]),
                samples: indices.map(index => SURFACE_SAMPLES[index]),
                // Adjacent cache corners sampled by SceneTileModel. Even entries are corners,
                // odd entries are midpoints between this corner and the next.
                surfaceIndices: indices.map(index => CORNERS.indexOf(SURFACE_SAMPLES[index])),
            });
        }
        return triangles;
    })
));

export function underlayVertexHsl(colors, index) {
    const a = colors[index >> 1];
    if (!(index & 1)) return a;
    const b = colors[((index >> 1) + 1) & 3];
    // ColorUtil.mixHsl averages each packed component independently.
    const hue = ((a >> 10) + (b >> 10)) >> 1;
    const saturation = (((a >> 7) & 7) + ((b >> 7) & 7)) >> 1;
    const light = ((a & 127) + (b & 127)) >> 1;
    return (hue << 10) | (saturation << 7) | light;
}
