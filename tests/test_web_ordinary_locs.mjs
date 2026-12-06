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
