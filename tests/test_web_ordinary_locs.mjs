import assert from "node:assert/strict";
import test from "node:test";
import { ArchiveLocTypeLoader } from "../web/rs/config/loctype/LocTypeLoader.js";
import { SceneBuilder } from "../web/rs/scene/SceneBuilder.js";

test("ordinary placements preserve corner tiles, shape selection and complete model groups", async () => {
    const files = new Map([
        // Typed duplicate shapes select the first entry, and skip the low-detail block.
        [0, Uint8Array.of(1, 2, 0, 7, 4, 0, 8, 4, 5, 1, 0, 9, 0)],
        // An untyped model combines both parts for normal and diagonal scenery.
        [1, Uint8Array.of(7, 2, 0, 0, 0, 9, 0, 0, 0, 10, 0)],
    ]);
    const loader = new ArchiveLocTypeLoader({getArchive: async () => files});
    await loader.init();
    const builder = new SceneBuilder(null, loader);
    const data = Uint8Array.of(1, 1, 5 << 2 | 3, 0, 1, 0xc0, 0, 11 << 2, 0, 0);
    const square = () => ({planes: Array.from({length: 4}, () => ({locations: []})), types: {}});
    const full = square();
    builder.decodeLocs(full, data, {7: [0], 9: [0], 10: [0]});
    assert.deepEqual(full.planes[0].locations, [[0, 0, 0, 5, 3, [7]]]);
    assert.deepEqual(full.planes[3].locations, [[1, 63, 63, 11, 0, [9, 10]]]);
    const missing = square();
    builder.decodeLocs(missing, data, {7: [0], 9: [0]});
    assert.deepEqual(missing.planes[3].locations, []);
    assert.deepEqual(missing.modelIds, [7]);
});

test("a western neighbour contributes wall and rotated footprint shadows across the square edge", async () => {
    // Three locs at local (63,0). The wall and footprint overlap, and opcode 64 disables the third.
    const source = Uint8Array.of(1, 0x8f, 0xc1, 0, 0, 1, 0x8f, 0xc1, 41, 0, 1, 0x8f, 0xc1, 2, 0, 0);
    const files = new Map([
        [0, Uint8Array.of(1, 1, 0, 7, 0, 0)],
        [1, Uint8Array.of(5, 1, 0, 8, 15, 2, 24, 0, 1, 0)],
        [2, Uint8Array.of(1, 1, 0, 7, 0, 64, 0)],
    ]);
    const loader = new ArchiveLocTypeLoader({getArchive: async () => files});
    await loader.init();
    const builder = new SceneBuilder({getLocData: async (x, y) => x === 49 && y === 50 ? source : undefined}, loader);
    const square = {square: [50, 50], planes: Array.from({length: 4}, () => ({}))};
    await builder.buildSquareShadows(square, new AbortController().signal);
    assert.deepEqual(square.planes.map(p => p.shadowCorners), [
        [[-1, 0, 50], [-1, 1, 50], [0, 0, 15], [0, 1, 15], [1, 0, 15], [1, 1, 15]], [], [], [],
    ]);
});
