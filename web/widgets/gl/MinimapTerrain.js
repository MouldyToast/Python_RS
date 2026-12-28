// Rev 239 client.du. Rasterised triangle masks from the supplied zoom-enabled
// reference, bit zero at the north-west. Shapes 0 and 1 are solid colours.
const shapes = [
    0n, 0xffffffffffffffffn, 0x7f3f1f0f07030100n, 0x000101030307070fn,
    0x8080c0c0e0e0f0f0n, 0xfffefefcfcf8f8f0n, 0x7f7f3f3f1f1f0f0fn,
    0x0f0f0f0f0f0f0f0fn, 0x0703010000000000n, 0xf8fcfeffffffffffn,
    0x00010103070f3fffn, 0xfffefefcf8f0c000n, 0x7e3c000000000000n,
];
const rotations = [0x0108, 0x7801, 0x7178, 0x0871];
const masks = [];

// The reciprocal is truncated *before* multiplying the pixel centre.
// Adjacent fractional tiles can have different widths and heights.
function tileMask(shape, width, height) {
    const key = shape * 81 + width * 9 + height;
    if (masks[key]) return masks[key];
    const bits = shapes[shape >> 2], turn = rotations[shape & 3];
    const dx = Math.trunc(128 / width), dy = Math.trunc(128 / height);
    const mask = new Uint8Array(width * height);
    for (let y = 0; y < height; y++) {
        const v = (((8 * y + 4) * dy >> 7) ^ (turn >> 4 & 15)) * (turn & 15);
        for (let x = 0; x < width; x++) {
            const u = (((8 * x + 4) * dx >> 7) ^ (turn >> 12)) * (turn >> 8 & 15);
            mask[y * width + x] = Number((bits >> BigInt(v + u)) & 1n);
        }
    }
    masks[key] = mask;
    return mask;
}

function paint(pixels, side, left, top, right, bottom, packed, overlay) {
    const shape = packed >>> 24, under = packed & 0xffffff;
    const start = Math.max(0, left), end = Math.min(side, bottom);
    if (shape < 8) {
        if (shape < 4 && !under) return;
        const color = shape < 4 ? under | 0xff000000 : overlay;
        for (let y = top; y < end; y++) {
            for (let i = y * side + start, stop = y * side + right; i < stop; i++) pixels[i] = color;
        }
        return;
    }
    const width = right - left, mask = tileMask(shape, width, bottom - top);
    for (let y = top; y < end; y++) {
        let sample = (y - top) * width + start - left;
        for (let x = start; x < right; x++) {
            if (mask[sample++]) pixels[y * side + x] = overlay;
            else if (under) pixels[y * side + x] = under | 0xff000000;
        }
    }
}

export function rasterTerrain(surface, maps) {
    const {ground, side, x0, z0, sx, sz, zoom} = surface;
    ground.fill(0xff010000); // client.ek clears to RGB 1.
    for (const {terrain, x, z, size} of maps) {
        if (!terrain) continue;
        const xStart = Math.max(0, x0 - x), zStart = Math.max(0, z0 - z);
        const baseX = sx + (x - x0) * zoom, baseZ = sz - (z - z0) * zoom;
        for (let j = zStart; j < size; j++) {
            const top = Math.trunc(baseZ - (j + 1) * zoom);
            if (top < 0) break;
            const bottom = Math.trunc(baseZ - j * zoom);
            let left = Math.trunc(baseX + xStart * zoom);
            for (let i = xStart; i < size; i++) {
                const right = Math.trunc(baseX + (i + 1) * zoom);
                if (right > side) break;
                const index = (j * size + i) * 2;
                paint(ground, side, left, top, right, bottom, terrain[index], terrain[index + 1]);
                left = right;
            }
        }
        // Replay linked, current and promoted surfaces in their original order.
        for (let k = 2 * size * size; k < terrain.length; k += 3) {
            const i = terrain[k] % size, j = Math.floor(terrain[k] / size);
            if (i < xStart || j < zStart) continue;
            const top = Math.trunc(baseZ - (j + 1) * zoom), right = Math.trunc(baseX + (i + 1) * zoom);
            if (top < 0 || right > side) continue;
            paint(ground, side, Math.trunc(baseX + i * zoom), top, right, Math.trunc(baseZ - j * zoom),
                terrain[k + 1], terrain[k + 2]);
        }
    }
}
