import assert from "node:assert/strict";
import test from "node:test";

import { buildTerrainPickData, makeGeometry as build } from "../web/render/loader/SdMapDataLoader.js";
import { getLocPlaneCullLevelForFlags, getSceneLocs } from "../web/render/loc/SceneLocs.js";
import { sceneryVisibleOnLevel } from "../web/scene_geometry.js";
import { pickSceneTerrain } from "../web/render/render/terrain/pick.js";
import { findSceneryCutouts } from "../web/render/loader/HdTerrainGaps.js";
import { OverlayFloorType } from "../web/rs/config/floortype/OverlayFloorType.js";
import { adjustHslLight } from "../web/rs/util/ColorUtil.js";

const x = 21;
const z = 15;
const tile = x * 64 + z;

function makeGeometry(...args) {
    const result = build(...args);
    const terrainEnd = result.floor.length;
    return {...result, geometry: result.floor, terrainEnd, opaqueEnd: terrainEnd + result.opaqueEnd};
}

function plane() {
    return {
        heights: Array(4096).fill(0), colors: Array(4096).fill(null),
        floorTextures: {}, overlays: {}, renderFlags: {}, locations: [],
    };
}

function tileTriangles(planes, layers = new Map(), level = 0, smoothTerrain = false, height = () => 0, options) {
    const { geometry, terrainEnd } = makeGeometry({ planes, smoothTerrain }, level, layers, height, null, undefined, options);
    const triangles = [];
    for (let start = 0; start < terrainEnd; start += 27) {
        const cx = (geometry[start] + geometry[start + 9] + geometry[start + 18]) / 3 + 32;
        const cz = (geometry[start + 2] + geometry[start + 11] + geometry[start + 20]) / 3 + 32;
        if (Math.floor(cx) !== x || Math.floor(cz) !== z) continue;
        triangles.push(geometry.subarray(start, start + 27));
    }
    return triangles;
}

function isBlack(triangle) {
    return [3, 4, 5, 12, 13, 14, 21, 22, 23].every(index => triangle[index] === 0);
}

const hd = {hdMaterials: true};

function hdTileTriangles(planes, layers, level, smoothTerrain, height) {
    return tileTriangles(planes, layers, level, smoothTerrain, height, hd);
}

test("standard WebGL leaves the shaped overlay at 2327,3115 transparent and pickable", () => {
    const ground = plane(), ledge = plane();
    ground.colors[tile] = 0x665533;
    ledge.colors[tile] = 0x806630;
    // Cache 2796 overlay 161 has a magenta primary colour and a minimap colour.
    ledge.overlays[tile] = [null, null, 4, 1, 0x654d0b];
    ledge.renderFlags[tile] = 3;
    const planes = [ground, ledge, plane(), plane()];
    planes[3].overlays[tile] = [null, null, 0, 0];
    planes[3].renderFlags[tile] = 9;
    const height = (_x, _z, level) => [352, 592, 936, 1176][level] / 128;
    for (const farOnly of [false, true]) {
        const faces = tileTriangles(planes, new Map(), 0, false, height, {allPlanes: true, farOnly});
        assert.equal(faces.length, 3);
        assert.ok(faces.every(face => !isBlack(face)));
    }
    const {terrainPickTileOffsets: offsets, terrainPickPlanes} = buildTerrainPickData({planes}, height);
    const index = z * 64 + x;
    // Keep the invisible bridge deck, but the transparent VIS_BELOW tile on
    // source plane 3 must not intercept clicks as an upper floor or as ground.
    assert.deepEqual([...terrainPickPlanes.slice(offsets[index], offsets[index + 1])], [1, 1, 1, 0, 0]);
    assert.equal(hdTileTriangles(planes, new Map(), 0, false, height).filter(isBlack).length, 2);
});

test("bridge surface covers a magenta gap on linked ground", () => {
    const ground = plane();
    const bridge = plane();
    ground.colors[tile] = 0x3d2b0b;
    ground.overlays[tile] = [null, null, 1, 2];
    bridge.overlays[tile] = [0x505050, null, 0, 0];
    bridge.renderFlags[tile] = 2;

    const triangles = hdTileTriangles([ground, bridge]);
    assert.equal(triangles.length, 3);
    assert.ok(triangles.every(triangle => !isBlack(triangle)));
});

test("shaped water takes dry bank colours while retaining its water triangles", () => {
    const ground = plane();
    const upper = plane();
    ground.overlays[tile] = [null, 1, 9, 1];
    ground.overlays[tile - 64] = [0x6d5b2b, null, 0, 0];
    ground.colors[tile - 1] = 0x654d0b;
    ground.colors[tile + 1] = 0x654d0b;
    const triangles = hdTileTriangles([ground, upper], new Map([[1, 0]]));
    assert.equal(triangles.length, 6);
    assert.equal(triangles.filter(triangle => triangle[8] === 0).length, 3);
    assert.ok(triangles.every(triangle => !isBlack(triangle)));
});

for (const [worldX, worldZ, waterShape, bankShape, waterFaces, bankFaces] of [
    [3247, 3165, 4, 2, 2, 1],
    [3228, 3272, 3, 5, 1, 2],
]) {
    test(`cache 2777 shoreline shapes at ${worldX},${worldZ} retain the authored bank`, () => {
        const ground = plane();
        const bank = plane();
        // Both cache tiles use texture 1 on plane 0 and forced-ground overlay 21 on plane 1.
        const bankColor = 0x6d5b2b;
        ground.overlays[tile] = [null, 1, waterShape, 0];
        ground.overlays[tile - 64] = [bankColor, null, 0, 0];
        bank.overlays[tile] = [bankColor, null, bankShape, 0];
        bank.renderFlags[tile] = 8;
        const layers = new Map([[1, 0]]);
        const triangles = tileTriangles([ground, bank], layers);
        assert.deepEqual(hdTileTriangles([ground, bank], layers), triangles);
        assert.equal(triangles.length, waterFaces + bankFaces);
        const dry = triangles.filter(triangle => triangle[8] === -1);
        assert.equal(dry.length, bankFaces);
        const hsl = adjustHslLight(OverlayFloorType.packedHsl(bankColor), 84);
        assert.ok(dry.every(triangle => [3, 12, 21].every(i => triangle[i] === -1 - hsl)));
        assert.equal(tileTriangles([ground, bank], layers, 1).length, 0);
    });
}

for (const [worldX, worldZ, swamp, bank, heights, count] of [
    [2203, 3072, null, [0, 0], [80, 224, 224, 80], 2],
    [2207, 3072, [1, 3], [1, 1], [80, 80, 80, 224], 2],
    [2208, 3095, [8, 2], [7, 2], [80, 80, 80, 80], 4],
    [2214, 3107, [9, 3], [10, 3], [80, 80, 328, 80], 6],
]) {
    test(`cache 2796 Zul-Andra bank at ${worldX},${worldZ} draws without a coplanar cap`, () => {
        const ground = plane(), upper = plane();
        // Untextured swamp overlay 85 and forced-ground bank overlay 81.
        if (swamp) ground.overlays[tile] = [0x303525, null, ...swamp];
        upper.overlays[tile] = [0x504020, null, ...bank];
        upper.renderFlags[tile] = 9;
        const [sw, se, ne, nw] = heights;
        const height = (tx, tz) => (tz <= z ? (tx <= x ? sw : se) : (tx <= x ? nw : ne)) / 128;
        const triangles = tileTriangles([ground, upper], new Map(), 0, false, height);
        assert.deepEqual(hdTileTriangles([ground, upper], new Map(), 0, false, height), triangles);
        assert.equal(triangles.length, count);
        assert.ok(triangles.every(triangle => !isBlack(triangle)));
    });
}

test("forced ground only replaces the missing faces it covers at the same height", () => {
    const ground = plane(), upper = plane();
    upper.renderFlags[tile] = 8;
    for (const planes of [[ground, upper], [ground, plane(), upper], [ground, plane(), plane(), upper]]) {
        upper.overlays[tile] = [0x504020, null, 1, 0];
        assert.equal(hdTileTriangles(planes).filter(isBlack).length, 1);
        const raised = (_x, _z, level) => level / 8;
        assert.equal(hdTileTriangles(planes, new Map(), 0, false, raised).filter(isBlack).length, 2);
        upper.overlays[tile] = [null, null, 0, 0];
        assert.equal(hdTileTriangles(planes).filter(isBlack).length, 2);
    }
});

test("only HD fills an empty ground tile with a black cap", () => {
    assert.equal(tileTriangles([plane()]).length, 0);
    const triangles = hdTileTriangles([plane()]);
    assert.equal(triangles.length, 2);
    assert.ok(triangles.every(isBlack));
});

test("a deck draws authored terrain and keeps transparent floor faces for picking", () => {
    const ground = plane(), deck = plane();
    ground.present = new Uint8Array(4096);
    deck.present = new Uint8Array(4096);
    ground.present[tile] = deck.present[tile] = deck.present[tile + 1] = 1;
    deck.overlays[tile] = [null, null, 0, 0];
    deck.colors[tile + 1] = 0x7e6d5d;
    const scene = {planes: [ground, deck]};
    const height = (_x, _z, level) => level === 1 ? 0.25 : 0;
    const options = {instance: true, worldEntity: true, allPlanes: true};
    const {terrainEnd} = makeGeometry(scene, 0, new Map(), height, null, undefined, options);
    assert.equal(terrainEnd, 6 * 9);
    const {terrainPickTileOffsets, terrainPickPlanes} = buildTerrainPickData(scene, height);
    const pickIndex = z * 64 + x;
    assert.equal(terrainPickTileOffsets[pickIndex + 1] - terrainPickTileOffsets[pickIndex], 2);
    assert.equal(terrainPickPlanes[terrainPickTileOffsets[pickIndex]], 5);
});

test("below-floor scenery protects the cutouts across its rotated footprint", () => {
    const ground = plane();
    ground.overlays[tile] = [null, null, 0, 0];
    ground.overlays[tile + 64] = [null, null, 0, 0];
    ground.overlays[tile + 1] = [null, null, 0, 0];
    const locations = [[1, x, z, 10, 1, [1]]];
    const mesh = { vertices: [0, 0, 0, 0, 24, 0, 1, 0, 0], faces: [0, 1, 2, 49] };
    const scene = { planes: [ground], types: { 1: { width: 1, length: 2 } }, models: { 1: mesh } };

    assert.deepEqual([...findSceneryCutouts(scene, locations)], [tile, tile + 64]);
    mesh.vertices[4] = -24;
    assert.equal(findSceneryCutouts(scene, locations).size, 0);
});

test("a shaped bridge leaves linked water visible through its hidden face", () => {
    const ground = plane();
    const bridge = plane();
    ground.overlays[tile] = [0x687daa, 1, 0, 0];
    bridge.overlays[tile] = [0x5b5b5b, null, 1, 0];
    bridge.renderFlags[tile] = 2;
    const layers = new Map([[1, 0]]);

    const overWater = hdTileTriangles([ground, bridge], layers);
    assert.equal(overWater.length, 3);
    assert.equal(overWater.filter(triangle => triangle[8] === 0).length, 2);
    assert.ok(overWater.every(triangle => !isBlack(triangle)));

    ground.overlays[tile] = [0x687daa, null, 0, 0];
    assert.equal(hdTileTriangles([ground, bridge], layers).filter(isBlack).length, 1);
});

test("an empty tile leaves its below-floor shaft uncovered", () => {
    const ground = plane();
    ground.locations = [[1, x, z, 10, 0, [1]]];
    const mesh = { vertices: [0, 0, 0, 0, 128, 0, 0, 0, 128], faces: [0, 1, 2, 5400], materials: {} };
    const scene = {
        planes: [ground], models: { 1: mesh },
        types: { 1: { width: 1, length: 1, resize: [128, 128, 128], offset: [0, 0, 0], recolor: {} } },
    };
    const open = makeGeometry(scene, 0, new Map(), () => 0, null, undefined, hd);
    assert.equal(open.terrainEnd, (4096 - 1) * 54);
    assert.equal(open.opaqueEnd - open.terrainEnd, 27);

    mesh.vertices[4] = -128;
    assert.equal(makeGeometry(scene, 0, new Map(), () => 0, null, undefined, hd).terrainEnd, 4096 * 54);
});

test("terrain uses native integer light and weighted occlusion across a square edge", () => {
    const ground = plane();
    ground.floorTextures[0] = 7;
    const layers = new Map([[7, 0]]);
    function cornerShade(height) {
        const { geometry, terrainEnd } = makeGeometry({ planes: [ground] }, 0, layers, height);
        for (let i = 0; i < terrainEnd; i += 9) {
            if (geometry[i] === -32 && geometry[i + 2] === -32) return geometry[i + 3];
        }
        assert.fail("South-west corner was missing");
    }
    assert.equal(cornerShade(() => 0), 84 / 128);
    const slope = x => Number(x > 0);
    assert.equal(cornerShade(slope), 112 / 128);
    ground.shadowCorners = [[-1, 0, 50], [0, -1, 20], [1, 0, 24], [0, 1, 32], [0, 0, 15]];
    assert.equal(cornerShade(slope), (112 - 12 - 5 - 3 - 4 - 7) / 128);
});

test("shaped terrain averages lit overlay HSL and mixes underlay hues only in smooth mode", () => {
    const ground = plane();
    ground.colors[tile] = 0x404040;
    ground.overlays[tile] = [0x808080, null, 2, 0];
    ground.shadowCorners = [[x, z + 1, 32]];
    ground.underlayCorners = [];
    const southWest = x * 65 + z;
    const underlayRow = (3 << 10) | (7 << 7);
    ground.underlayCorners[southWest] = underlayRow | 96;
    ground.underlayCorners[southWest + 1] = (18 << 10) | 80;
    ground.underlayCorners[southWest + 66] = (4 << 10) | 96;

    for (const smooth of [false, true]) {
        const northEdge = new Map();
        for (const triangle of tileTriangles([ground], new Map(), 0, smooth)) {
            for (let i = 0; i < triangle.length; i += 9) {
                const rgb = [...triangle.subarray(i + 3, i + 6)];
                if (rgb[0] >= 0) assert.ok(rgb.every(channel => channel >= 0 && channel <= 1));
                if (triangle[i] === x - 31.5 && triangle[i + 2] === z - 31) {
                    northEdge.set(rgb.join(","), rgb);
                }
            }
        }
        // Gray packs to HSL 64. The two lit edge values are 34 and 38.
        assert.ok(northEdge.delete("-37,0,0"));
        assert.equal(northEdge.size, 1);
        const [underlay] = northEdge.values();
        const mixed = smooth ? (11 << 10) | (((80 * 68 >> 7) + (96 * 76 >> 7)) >> 1) :
            underlayRow | (((96 * 68 >> 7) + (96 * 76 >> 7)) >> 1);
        assert.deepEqual(underlay, [-1 - mixed, 0, 0]);
    }
});

test("paired transparent Falador bridge overlays leave room for deck geometry", () => {
    const ground = plane();
    const bridge = plane();
    ground.colors[tile] = 0x3d2b0b;
    ground.overlays[tile] = [null, null, 0, 0];
    bridge.overlays[tile] = [null, null, 0, 0];
    bridge.renderFlags[tile] = 2;

    assert.equal(hdTileTriangles([ground, bridge]).length, 0);
    bridge.renderFlags[tile] = 0;
    assert.equal(hdTileTriangles([ground, bridge]).filter(isBlack).length, 2);
});

test("shaped tile openings expose below-floor scenery on either side of the overlay", () => {
    const ground = plane();
    ground.colors[tile] = 0x644e1e;
    ground.overlays[tile] = [null, null, 6, 1];
    ground.locations = [[1, x, z, 22, 1, [1]]];
    const mesh = { vertices: [0, 0, 0, 0, 32, 0, 128, 0, 128], faces: [0, 1, 2, 5400], materials: {} };
    const scene = {
        planes: [ground], models: { 1: mesh },
        types: { 1: { width: 1, length: 1, resize: [128, 128, 128], offset: [0, 0, 0], recolor: {} } },
    };
    function countTileFaces() {
        const { geometry, terrainEnd } = makeGeometry(scene, 0, new Map(), () => 0, null, undefined, hd);
        let visible = 0, black = 0;
        for (let start = 0; start < terrainEnd; start += 27) {
            const triangle = geometry.subarray(start, start + 27);
            const cx = (triangle[0] + triangle[9] + triangle[18]) / 3 + 32;
            const cz = (triangle[2] + triangle[11] + triangle[20]) / 3 + 32;
            if (Math.floor(cx) !== x || Math.floor(cz) !== z) continue;
            if (isBlack(triangle)) black++;
            else visible++;
        }
        return [visible, black];
    }
    assert.deepEqual(countTileFaces(), [2, 0]);
    mesh.vertices[4] = -32;
    assert.deepEqual(countTileFaces(), [2, 2]);

    ground.colors[tile] = null;
    ground.overlays[tile] = [0x787060, null, 6, 1];
    assert.deepEqual(countTileFaces(), [2, 2]);
    mesh.vertices[4] = 32;
    assert.deepEqual(countTileFaces(), [2, 0]);
});

test("indexed terrain ranges survive worker transfer and cull at the nearest chunk edge", async () => {
    const {indexTerrain} = await import("../web/render/buffer/SceneBuffer.js");
    const {drawTerrain} = await import("../web/render/render/draw2.js");
    const ground = plane();
    ground.colors.fill(0x448844);
    const mesh = makeGeometry({planes: [ground]}, 0, new Map(), () => 0);
    indexTerrain(mesh);
    const drawRanges = structuredClone(mesh.drawRanges);
    assert.equal(drawRanges.length, 64);
    const chunkSize = 8 * 8 * 6;
    assert.equal(mesh.indices.length, 64 * chunkSize);
    for (const [i, range] of drawRanges.entries()) {
        assert.deepEqual(range.chunk, [Math.floor(i / 8) * 8, i % 8 * 8]);
        assert.equal(range.offset, i * chunkSize * 4);
        assert.equal(range.elements, chunkSize);
    }
    const calls = [];
    const gl = {drawElements(mode, count, type, offset) { calls.push([offset, count]); }};
    const square = {x: 3200, z: 3200, drawRanges};
    drawTerrain(gl, square, {x: 3182.99, y: 3232}, 25, () => true);
    assert.deepEqual(calls, [[0, 8 * chunkSize]]);
    calls.length = 0;
    drawTerrain(gl, square, {x: 3183, y: 3232}, 25, bounds => bounds.min[2] >= 0);
    assert.deepEqual(calls, [[4 * chunkSize * 4, 4 * chunkSize], [12 * chunkSize * 4, 4 * chunkSize]]);
});

test("the bank and swamp share one visibility decision at the edge of an 8x8 chunk", async () => {
    const {indexTerrain} = await import("../web/render/buffer/SceneBuffer.js");
    const {drawTerrain} = await import("../web/render/render/draw2.js");
    const ground = plane(), bank = plane();
    ground.colors.fill(0x303525);
    // Square (34, 48). The chunk starts at z=3088, but its first bank is at 3091.
    const edge = 24 * 64 + 19;
    ground.colors[edge] = null;
    bank.renderFlags[edge] = 9;
    bank.overlays[edge] = [0x504020, null, 0, 0];
    const scene = {planes: [ground, bank]};
    const mesh = makeGeometry(scene, 0, new Map(), () => 0, null, undefined, {allPlanes: true});
    indexTerrain(mesh, scene);
    const square = {x: 2176, z: 3072, ...mesh};
    const calls = [];
    const gl = {drawElements(mode, count, type, offset) { calls.push([offset, count]); }};
    for (const lod of [20, 10]) {
        calls.length = 0;
        drawTerrain(gl, square, {x: 2205.5, y: 3070.5}, 20, () => true, lod);
        assert.deepEqual(calls[0], [0, 6]);
        calls.length = 0;
        drawTerrain(gl, square, {x: 2205.5, y: 3067.5}, 20, () => true, lod);
        assert.ok(calls.every(([offset]) => offset >= 24));
    }
});

test("far terrain retains chunk seams and switches exactly beyond 23 tiles", async () => {
    const {indexTerrain} = await import("../web/render/buffer/SceneBuffer.js");
    const {drawTerrain} = await import("../web/render/render/draw2.js");
    const ground = plane();
    ground.colors.fill(0x448844);
    ground.floorIds = new Uint32Array(4096).fill(1);
    ground.underlayCorners = Array(4225).fill(1200);
    const scene = {planes: [ground]};
    const mesh = makeGeometry(scene, 0, new Map(), () => 0);
    indexTerrain(mesh, scene);
    const far = mesh.drawRangesLod[0];
    // Sixteen four-triangle fans plus one midpoint per exposed patch edge.
    assert.equal(far.elements, (16 * 4 + 16) * 3);
    assert.equal(far.offset, mesh.floor.length / 9 * 4);
    const square = {...mesh, x: 3200, z: 3200};
    for (const [x, expected] of [[3177, mesh.drawRanges[0]], [3176.99, far]]) {
        const calls = [];
        const gl = {drawElements(mode, count, type, offset) { calls.push([offset, count]); }};
        drawTerrain(gl, square, {x, y: 3200}, 25, bounds => bounds.min[2] === -32, 23);
        assert.deepEqual(calls, [[expected.offset, expected.elements]]);
    }
});

test("far terrain preserves the original triangles under scenery and across floor IDs", async () => {
    const {indexTerrain} = await import("../web/render/buffer/SceneBuffer.js");
    const ground = plane();
    ground.colors.fill(0x448844);
    ground.floorIds = new Uint32Array(4096).fill(1);
    ground.floorIds[2] = 2;
    ground.underlayCorners = Array(4225).fill(1200);
    ground.locPlacements = [[1, 0, 0, 10, 0]];
    const scene = {planes: [ground]};
    const mesh = makeGeometry(scene, 0, new Map(), () => 0);
    indexTerrain(mesh, scene);
    const start = mesh.drawRangesLod[0].offset / 4;
    const original = [0, 1, 8, 9, 2, 3, 10, 11].flatMap(tile =>
        Array.from(mesh.indices.subarray(tile * 6, tile * 6 + 6)));
    assert.deepEqual(Array.from(mesh.indices.subarray(start, start + original.length)), original);
});

test("VIS_BELOW groups each source exactly once across all flag combinations and bridge states", () => {
    const planes = Array.from({length: 4}, plane);
    const height = (_x, _z, source) => source;
    // One column per combination. Bit 4 selects a bridge, bits 0..3 select flagged floors.
    for (let column = 0; column < 32; column++) {
        for (const [source, floor] of planes.entries()) {
            const i = column * 64 + z;
            floor.colors[i] = 0x665533;
            floor.renderFlags[i] = (column & (1 << source) ? 8 : 0) | (source === 1 && column >= 16 ? 2 : 0);
        }
    }
    const scene = {planes};
    const picks = buildTerrainPickData(scene, height);
    const numeric = (a, b) => a - b;
    for (const instance of [false, true]) {
        const mesh = build(scene, 1, new Map(), height, null, undefined,
            {allPlanes: true, instance, roofCutawayGeometry: true});
        const groups = Array.from({length: 32}, () => []);
        for (const range of mesh.drawRanges) {
            const start = range.offset / 4;
            for (let v = start; v < start + range.elements; v += 6) {
                const column = Math.min(mesh.floor[v * 9], mesh.floor[(v + 1) * 9], mesh.floor[(v + 2) * 9]) + 32;
                assert.equal(mesh.floor[v * 9 + 1], range.batchKey - 1.5);
                groups[column].push(range.planeCullLevel << 2 | range.batchKey);
            }
        }
        for (const [column, actual] of groups.entries()) {
            const expected = [];
            const flags = source => planes[source].renderFlags[column * 64 + z];
            for (let source = 0; source < 4; source++) {
                const linked = column >= 16 ? Math.max(0, source - 1) : source;
                const draw = column & (1 << source) ? 0 : linked;
                expected.push(draw << 2 | source);
                assert.equal(getLocPlaneCullLevelForFlags(source, 10, flags), draw);
                for (let level = 0; level < 4; level++) {
                    assert.equal(sceneryVisibleOnLevel(scene, level, source, column * 64 + z), draw === level);
                }
            }
            assert.deepEqual(actual.sort(numeric), expected.sort(numeric));
            const i = z * 64 + column;
            const hits = picks.terrainPickPlanes.slice(picks.terrainPickTileOffsets[i], picks.terrainPickTileOffsets[i + 1]);
            assert.deepEqual([...hits].sort(numeric), expected.flatMap(value => [value, value]));
        }
    }
});

test("cache 2796 mountain stays visible and pickable with Hide Roofs and cutaway", async () => {
    const {indexTerrain} = await import("../web/render/buffer/SceneBuffer.js");
    const {drawTerrain} = await import("../web/render/render/draw2.js");
    const planes = Array.from({length: 4}, plane);
    const height = (_x, _z, source) => source;
    const columns = [2320, 2321, 2322, 2329];
    for (const worldX of columns) {
        const i = (worldX - 2304) * 64 + 49;
        const flags = worldX === 2329 ? [1, 3, 9, 9] : [1, 9, 9, 9];
        planes.forEach((floor, level) => { floor.renderFlags[i] = flags[level]; });
        planes[2].colors[i] = 0x665533;
    }
    // An ordinary upper floor in the same chunk must still be culled.
    planes[2].colors[19 * 64 + 49] = 0x665533;
    const scene = {planes};
    const mesh = build(scene, 1, new Map(), height, null, undefined, {allPlanes: true, roofCutawayGeometry: true});
    indexTerrain(mesh, scene);
    const square = {...mesh, ...buildTerrainPickData(scene, height, 1), x: 2304, z: 3072,
        getLocalTileSpan: () => 64, getRenderBaseTileX: () => 2304, getRenderBaseTileY: () => 3072};
    const mask = {span: 64, planes: new Uint8Array(4096).fill(1)};
    for (const lod of [0, 90]) {
        let count = 0;
        const gl = {drawElements(_mode, n) { count += n; }};
        drawTerrain(gl, square, {x: 2329, y: 3121}, 90, () => true, lod, 1, mask);
        assert.equal(count, columns.length * 6);
    }
    const host = {mapManager: {visibleMaps: [square], visibleMapCount: 1}, roofPlaneLimit: 1,
        roofCutaway: {getMask: () => mask}};
    for (const worldX of columns) {
        assert.equal(mesh.roofTerrainPlanes[49 * 64 + worldX - 2304], 0);
        const ray = {eye: [worldX + 0.3, 4, 3121.5], direction: [0, -1, 0], near: 0, far: 10};
        assert.equal(pickSceneTerrain(host, ray).plane, 2);
    }
});

test("VIS_BELOW overrides roof shape promotion on original and added bridge scenery", () => {
    const scene = {sizeX: 1, sizeY: 1, tileRenderFlags: [0, 2, 8, 0].map(flag => [[flag]])};
    for (const type of [0, 4, 10, 12, 21]) {
        for (const added of [false, true]) {
            const loc = {x: 0, y: 0, type, rotation: 0, sizeX: 1, sizeY: 1, level: 1, heightLevel: 2, added};
            scene.locations = [loc];
            const render = getSceneLocs(scene).get(loc);
            assert.equal(render.logicalLevel, 1);
            assert.equal(render.planeCullLevel, 0);
            assert.equal(getLocPlaneCullLevelForFlags(2, type, level => scene.tileRenderFlags[level][0][0]), 0);
        }
    }
    assert.equal(getLocPlaneCullLevelForFlags(1, 12, () => 0), 2);
});

test("terrain batches split on the draw plane even when linked surfaces share their source plane", async () => {
    const {drawTerrain} = await import("../web/render/render/draw2.js");
    const drawRanges = [0, 0, 1, 1, 2].map((planeCullLevel, i) =>
        ({batchKey: 2, planeCullLevel, offset: i * 12, elements: 3}));
    const square = {x: 0, z: 0, drawRanges};
    const calls = [];
    let layer;
    const gl = {drawElements(mode, count, type, offset) { calls.push([layer, count, offset]); }};
    drawTerrain(gl, square, {x: 0, y: 0}, 25, () => true, 25, 1, undefined, undefined, value => layer = value);
    assert.deepEqual(calls, [[0, 6, 0], [1, 6, 24]]);
});
