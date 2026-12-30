// Adapted from TSPS FarMapData. See web/runelite/LICENSE-TSPS.
// SD vertices are three packed uint32 words. Command offsets are bytes.
// Only freshly built horizon lists enter here, never shared chunk views.
export function compactFarGeometry(vertices, indices, lists, faceBias) {
    const remap = new Int32Array(vertices.length / 3).fill(-1);
    const sources = new Uint32Array(remap.length);
    let size = 0;
    for (const list of lists) for (const range of list) size += range.elements;
    const packed = new Uint32Array(size);
    let count = 0, next = 0;
    const ranges = lists.map(list => list.map(range => {
        const start = range.offset / 4, end = start + range.elements;
        if (!Number.isInteger(start) || start < 0 || end > indices.length) throw new RangeError("Far draw range");
        const offset = next * 4;
        for (let i = start; i < end; i++) {
            const source = indices[i];
            if (source >= remap.length) throw new RangeError("Far vertex");
            if (remap[source] === -1) {
                remap[source] = count;
                sources[count++] = source;
            }
            packed[next++] = remap[source];
        }
        return {...range, offset};
    }));
    const words = new Uint32Array(count * 3);
    const biases = faceBias && new Int8Array(count);
    for (let i = 0; i < count; i++) {
        if (biases) biases[i] = faceBias[sources[i]];
        const source = sources[i] * 3;
        for (let j = 0; j < 3; j++) words[i * 3 + j] = vertices[source + j];
    }
    return {vertices: words, indices: packed, ranges, faceBias: biases};
}

export function compactFarMap(data) {
    const terrain = compactFarGeometry(data.terrainVertices, data.indices, [data.drawRangesLod]);
    data.terrainVertices = terrain.vertices;
    data.indices = terrain.indices;
    data.drawRanges = data.drawRangesLod = terrain.ranges[0];
    delete data.floor;
    const native = data.nativeScenery;
    if (native) {
        // The builder emitted only merged horizon commands. Model texture
        // rows already correspond to these draw IDs, including alpha.
        const tiers = [data.sceneryDrawRanges, data.sceneryDrawRangesAlpha];
        const packed = compactFarGeometry(native.vertices, native.indices,
            tiers.map(tier => tier.lod.map(range => range.native)), native.faceBias);
        native.vertices = packed.vertices;
        native.faceBias = packed.faceBias;
        native.indices = packed.indices;
        tiers.forEach((tier, i) => {
            tier.full = tier.lod = tier.lod.map((range, j) => ({...range, native: packed.ranges[i][j]}));
        });
    }
    data.farOnly = true;
    data.tileLocOffsetsByLevel = [];
    data.tileLocIdsByLevel = [];
    data.tileLocTypeRotByLevel = [];
    data.minimapIcons = [];
    data.minimapTerrain = [];
    return data;
}
