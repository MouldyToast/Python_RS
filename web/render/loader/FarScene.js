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
