import { sampleActorStandingHeightForWorldTile } from "../web/game/scene/BridgeHeightSampler.js";
import assert from "node:assert/strict";
import test from "node:test";
import {
    HEIGHT_MAP_LAYERS, TILE_SURFACE_NONE, TILE_SURFACE_PLAIN, TILE_SURFACE_SHAPED,
} from "../web/game/scene/TileSurface.js";
import { loadHeightMapTextureData } from "../web/render/loader/SdMapDataLoader.js";

test("height maps retain original height planes and use linked tile surfaces across square borders", () => {
    function square(x, z) {
        return {
            square: [x, z],
            planes: Array.from({ length: 4 }, () =>
                ({ colors: {}, overlays: {}, floorTextures: {}, renderFlags: {} })),
        };
    }
    const center = square(4, 7);
    const east = square(5, 7);
    const tile = 2 * 64 + 3;
    center.planes[0].colors[tile] = 0;
    center.planes[1].overlays[tile] = [null, null, 0, 0];
    center.planes[1].renderFlags[tile] = 2;
    center.planes[2].overlays[tile] = [0x123456, null, 2, 0];
    east.planes[0].floorTextures[3] = 0;
    const squares = new Map([["4,7", center], ["5,7", east]]);
    const data = loadHeightMapTextureData(center, squares, (plane, x, z) =>
        (plane * 100 + x - 256 - 2 * (z - 448)) * 8 / 128);

    assert.ok(data instanceof Int16Array);
    assert.equal(data.length, 76 * 76 * HEIGHT_MAP_LAYERS);
    const sample = (layer, x, z) => data[(layer * 76 + z + 6) * 76 + x + 6];
    assert.equal(sample(0, 2, 3), -4);
    assert.equal(sample(1, 2, 3), 96);
    assert.equal(sample(4, 2, 3), TILE_SURFACE_NONE);
    assert.equal(sample(5, 2, 3), TILE_SURFACE_SHAPED);
    assert.equal(sample(7, 2, 3), TILE_SURFACE_NONE);
    assert.equal(sample(0, 64, 3), 58);
    assert.equal(sample(4, 64, 3), TILE_SURFACE_PLAIN);
    assert.equal(sample(4, -1, 3), TILE_SURFACE_NONE);
});

test("camera grounding follows the shader's plain-tile split and highest footprint sample", () => {
    const heights = new Int16Array(76 * 76 * HEIGHT_MAP_LAYERS);
    heights[6 * 76 + 7] = 16;
    heights[4 * 76 * 76 + 6 * 76 + 6] = TILE_SURFACE_PLAIN;
    const square = { x: 0, z: 0, heightMapTextureData: heights };
    assert.equal(sampleActorStandingHeightForWorldTile(square, 0, 0.5, 0.5, 0), 0.5);
    assert.equal(sampleActorStandingHeightForWorldTile(square, 0, 0.5, 0.5, 32), 0.75);
    heights[4 * 76 * 76 + 6 * 76 + 6] = TILE_SURFACE_SHAPED;
    assert.equal(sampleActorStandingHeightForWorldTile(square, 0, 0.5, 0.5, 0), 0.25);
});
