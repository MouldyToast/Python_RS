import { TILE_FACES } from "../web/rs/scene/SceneTileModel.js";
import { sampleActorStandingHeightForWorldTile } from "../web/game/scene/BridgeHeightSampler.js";
import assert from "node:assert/strict";
import test from "node:test";
import {
    getTileSurfaceKind, tileSurfaceFaces, HEIGHT_MAP_LAYERS, TILE_SURFACE_NONE, TILE_SURFACE_PLAIN, TILE_SURFACE_SHAPED,
} from "../web/game/scene/TileSurface.js";
import { SceneBuilder } from "../web/rs/scene/SceneBuilder.js";
import { squareHeight } from "../web/scene_geometry.js";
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
    assert.equal(sample(5, 2, 3) & 3, TILE_SURFACE_SHAPED);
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
    heights[4 * 76 * 76 + 6 * 76 + 6] = getTileSurfaceKind(1, 1, true, true);
    assert.equal(sampleActorStandingHeightForWorldTile(square, 0, 0.5, 0.5, 0), 0.5);
    heights[4 * 76 * 76 + 6 * 76 + 6] = getTileSurfaceKind(2, 0, true, true);
    assert.equal(sampleActorStandingHeightForWorldTile(square, 0, 0.5, 0.5, 0), 0.25);
});

test("an ordinary cache square has the same shared edge before its neighbour streams", async () => {
    const reads = [];
    const builder = new SceneBuilder({
        async getTerrainData(x, z) {
            reads.push([x, z]);
            return [x, z];
        },
    });
    builder.decodeTerrain = (scene, [mx, mz], offsetX, offsetZ) => {
        for (let x = Math.max(0, offsetX); x < Math.min(scene.sizeX, offsetX + 64); x++) {
            for (let z = Math.max(0, offsetZ); z < Math.min(scene.sizeY, offsetZ + 64); z++) {
                scene.tileHeights[0][x][z] = -(mx * 64 + x - offsetX + mz * 64 + z - offsetZ) * 8;
                scene.tileUnderlays[0][x][z] = 1;
            }
        }
    };
    const materials = {underlays: [[0x1234, null]], overlays: [], components: []};
    const square = (x, z) => ({square: [x, z], size: 64, sourceTextureIds: [], textureIds: [],
        planes: Array.from({length: 4}, () => ({}))});
    const west = square(50, 50);
    await builder.buildSquareTerrain(west, materials);
    assert.equal(reads.length, 9);
    const east = square(51, 50);
    await builder.buildSquareTerrain(east, materials);
    const x = 51 * 64, z = 50 * 64 + 30;
    const expected = east.planes[0].heights[30] / 128;
    assert.notEqual(expected, west.planes[0].heights[63 * 64 + 30] / 128);
    assert.equal(squareHeight(new Map(), 0, x, z, west), expected);
    const data = loadHeightMapTextureData(west, new Map(), () => assert.fail("cache border should supply the sample"));
    assert.equal(data[36 * 76 + 70] * 8 / 128, expected);
    assert.equal(data[(4 * 76 + 36) * 76 + 70], TILE_SURFACE_PLAIN);
    assert.notEqual(data.buffer, west.terrainBorder.buffer);
    const exported = {...west, terrainBorder: Array.from(west.terrainBorder)};
    assert.deepEqual(loadHeightMapTextureData(exported, new Map()), data);
});

test("the height texture retains shaped faces when the worker discards overlays", () => {
    assert.equal(tileSurfaceFaces(TILE_SURFACE_NONE), undefined);
    for (let shape = 1; shape < TILE_FACES.length - 1; shape++) {
        for (let rotation = 0; rotation < 4; rotation++) {
            const code = getTileSurfaceKind(shape, rotation, true, true);
            assert.equal(code & 3, shape === 1 ? TILE_SURFACE_PLAIN : TILE_SURFACE_SHAPED);
            assert.equal(tileSurfaceFaces(code), TILE_FACES[shape + 1][rotation]);
        }
    }
});
