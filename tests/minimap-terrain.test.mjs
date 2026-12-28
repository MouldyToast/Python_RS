import assert from "node:assert/strict";
import test from "node:test";
import { MinimapImageRenderer } from "../web/rs/map/MinimapImageRenderer.js";
import { MinimapScenery } from "../web/widgets/gl/MinimapScenery.js";
import { loadInstanceMinimapData } from "../web/render/loader/SdMapDataLoader.js";

const mask = {width: 152, height: 152};
const empty = new Int16Array();
const rgb = (r, g, b) => (r | g << 8 | b << 16 | 0xff000000) >>> 0;

function solid(x, color) {
    const terrain = new Uint32Array(8192);
    for (let i = 0; i < 8192; i += 2) terrain[i] = color & 0xffffff;
    return {x, z: 0, size: 64, terrain, data: empty};
}

test("terrain crops the border, transposes source tiles and preserves overlay rotation", async () => {
    const image = new MinimapImageRenderer();
    const plane = {colors: [], overlays: {0: [123, null, 0, 0], 9: [456, null, 2, 3]}};
    const tiles = await image.renderTerrain({size: 4, planes: [plane]}, 0, 1);
    assert.equal(tiles.length, 8);
    assert.equal(tiles[2] >>> 24, 15);
    assert.equal(tiles[3] >>> 24, 255);
    assert.equal(tiles.filter(Boolean).length, 2);
});

test("colour zero skips solid paint but a shaped overlay clamps it to RGB 1", async () => {
    const image = new MinimapImageRenderer();
    const plane = {colors: [1, 1], underlayCorners: [96, 96],
        overlays: {0: [0xff00ff, null, 0, 0], 1: [0xff00ff, null, 1, 0]}};
    const tiles = await image.renderTerrain({size: 2, planes: [plane]}, 0);
    assert.equal(tiles[0], 0);
    assert.equal(tiles[4] >>> 24, 8);
    assert.ok(tiles[4] & 0xffffff);
    assert.equal(tiles[5], rgb(0, 0, 1));
});

test("bridges retain ground through a cutout, promoted floors paint last and hidden floors stay clear", async () => {
    const size = 104, tile = 70 * size + 51;
    const planes = () => Array.from({length: 4}, () => Array.from({length: size}, () => new Uint8Array(size)));
    const flags = planes(), blended = planes();
    flags[1][70][51] = 2;
    flags[2][70][51] = 8;
    flags[3][70][51] = 16;
    const tileModels = blended.map((values, level) => {
        values[70][51] = 96;
        const model = level === 1 ? {overlay: [0xff0000, null], shape: 6, rotation: 0} : {underlay: [1]};
        return {tiles: new Map([[tile, model]]), blended: values};
    });
    const state = {sceneBuilder: {locTypeLoader: {async init() {}}}, mapElementTypeLoader: {async init() {}},
        minimapImageRenderer: new MinimapImageRenderer()};
    const map = await loadInstanceMinimapData(state, {sizeX: size, tileRenderFlags: flags, tileModels, locations: []},
        {instance: {regionX: 403, regionY: 403}});
    const surface = new MinimapScenery();
    const view = {x: map.x + 70, z: map.z + 51, instanceMap: map};
    const colors = map.minimapTerrain.map((terrain, level) => {
        surface.prepare([{x: map.x, z: map.z, size, terrain, data: empty}], [], {...view, level}, mask, 2);
        return [...surface.ground.slice(82 * 168 + 84, 82 * 168 + 86)];
    });
    assert.notEqual(colors[0][0], colors[0][1]);
    assert.notEqual(colors[0][1], 0xff010000);
    assert.deepEqual(colors[1], [colors[0][1], colors[0][1]]);
    assert.deepEqual(colors[2], [0xff010000, 0xff010000]);
    assert.deepEqual(colors[3], colors[2]);
});

test("fractional tiles share an edge across squares and rotation reuses the grid", () => {
    const surface = new MinimapScenery(), west = solid(0, rgb(1, 2, 3)), east = solid(64, rgb(4, 5, 6));
    const maps = [west, east], sprites = [];
    for (let zoom = 2; zoom <= 8; zoom += 0.25) {
        for (let i = -8; i <= 8; i++) {
            const view = {x: 64 + i / 8, z: 32, level: 0};
            surface.prepare(maps, sprites, view, mask, zoom);
            const start = 84 * 168;
            const edge = Math.trunc(surface.sx + (64 - surface.x0) * zoom);
            assert.equal(surface.ground[start + edge - 1], rgb(1, 2, 3));
            assert.equal(surface.ground[start + edge], rgb(4, 5, 6));
            assert.equal(surface.prepare(maps, sprites, {...view, angle: 1}, mask, zoom), false);
        }
    }
});

test("a live sprite edit restores cached ground and a late floor replaces it", () => {
    const surface = new MinimapScenery(), map = solid(0, rgb(12, 34, 56));
    const view = {x: 32, z: 32, level: 0};
    const atlas = [{x: 0, y: 0, width: 4, height: 4, frameWidth: 4, frameHeight: 4,
        pixels: new Uint8Array(64).fill(255)}];
    const draw = m => surface.prepare([m], atlas, view, mask, 2);
    draw({...map, data: Int16Array.of(0, 32, 32, 1, 1, 1)});
    const index = 82 * 168 + 84;
    assert.equal(surface.pixels[index], 0xffffffff);
    assert.equal(surface.pixels.length, 168 ** 2);
    assert.equal(surface.ground[index], rgb(12, 34, 56));
    // A change to the backing data would be observable if a sprite edit rerasterised terrain.
    map.terrain[2 * (32 * 64 + 32)] = 1;
    draw(map);
    assert.equal(surface.pixels[index], rgb(12, 34, 56));
    assert.deepEqual(surface.pixels, surface.ground);
    draw(solid(0, rgb(6, 7, 8)));
    assert.equal(surface.pixels[index], rgb(6, 7, 8));
});
