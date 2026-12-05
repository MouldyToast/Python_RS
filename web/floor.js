// Tile shape tables follow xrsps SceneTileModel. See LICENSE-cache-model-reader.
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
            });
        }
        return triangles;
    })
));

// OverlayFloorType and ColorUtil.packHsl use 256-based RGB components.
const floorHslPalette = new Map();
export function floorRgbToHsl(rgb) {
    if (floorHslPalette.has(rgb)) return floorHslPalette.get(rgb);
    const r = (rgb >> 16 & 255) / 256;
    const g = (rgb >> 8 & 255) / 256;
    const b = (rgb & 255) / 256;
    const low = Math.min(r, g, b), high = Math.max(r, g, b);
    const range = high - low;
    const light = (low + high) / 2;
    let hue = 0, saturation = 0;
    if (range) {
        saturation = range / (light < 0.5 ? low + high : 2 - low - high);
        if (high === r) hue = (g - b) / range;
        else if (high === g) hue = 2 + (b - r) / range;
        else hue = 4 + (r - g) / range;
    }
    const lightness = Math.trunc(light * 256);
    let sat = Math.min(255, Math.trunc(saturation * 256));
    for (const threshold of [179, 192, 217, 243]) {
        if (lightness > threshold) sat >>= 1;
    }
    const hueIndex = Math.trunc(Math.trunc(hue / 6 * 256) / 4);
    const packed = ((hueIndex << 10) + ((sat >> 5) << 7) + (lightness >> 1)) & 0xffff;
    floorHslPalette.set(rgb, packed);
    return packed;
}

export function clampFloorLight(light) {
    return Math.max(2, Math.min(126, light));
}

export function blendLight(hsl, light) {
    return (hsl & 0xff80) | clampFloorLight(((hsl & 127) * light) >> 7);
}

function mixHsl(a, b) {
    return (((a >> 10) + (b >> 10)) >> 1) << 10 |
        ((((a >> 7) & 7) + ((b >> 7) & 7)) >> 1) << 7 |
        (((a & 127) + (b & 127)) >> 1);
}

// SceneTileModel samples a corner or the midpoint of exactly two corners.
export function floorSampleColor([sw, se, ne, nw], s, t, underlay) {
    const west = t === 0 ? sw : nw;
    const east = t === 0 ? se : ne;
    if (s === 0.5) return underlay ? mixHsl(west, east) : (west + east) >> 1;
    if (t === 0.5) {
        const south = s === 0 ? sw : se;
        const north = s === 0 ? nw : ne;
        return underlay ? mixHsl(south, north) : (south + north) >> 1;
    }
    return s === 0 ? west : east;
}
