import assert from "node:assert/strict";
import test from "node:test";

import { collectBorderScenery } from "../web/rs/scene/SceneNormals.js";
import { makeGeometry } from "../web/render/loader/SdMapDataLoader.js";
import { ModelData } from "../web/rs/model/ModelData.js";

function geometry(first, second, { shared, secondLevel = 0, width = 1, height = () => 0 }) {
    const ground = {
        heights: Array(4096).fill(0), colors: Array(4096).fill(null), floorTextures: {}, overlays: {},
    };
    const type = {
        width: 1, length: 1, resize: [128, 128, 128], offset: [0, 0, 0],
        mergeNormals: shared, recolor: {}, retexture: {},
    };
    const mesh = vertices => ({ vertices, faces: [0, 1, 2, 80], materials: {} });
    const placements = [[1, 0, 0, 10, 0, [1]], [2, width, 0, 10, 0, [2]]];
    const planes = secondLevel
        ? [{ ...ground, locations: placements.slice(0, 1) }, { locations: placements.slice(1) }]
        : [{ ...ground, locations: placements }];
    const result = makeGeometry({
        planes, types: { 1: { ...type, width }, 2: type }, models: { 1: mesh(first), 2: mesh(second) },
    }, 0, new Map(), height);
    return result.geometry.slice(result.terrainEnd);
}

test("adjacent shared-normal scenery smooths only exactly matched vertices", () => {
    const first = [64, 0, -64, 64, 0, 64, 0, -64, 0];
    const second = [-64, 0, -64, -64, 0, 64, 0, -64, 0];
    const unshared = geometry(first, second, { shared: false });
    const shared = geometry(first, second, { shared: true });
    const rgb = (vertices, index) => Array.from(vertices.slice(index * 9 + 3, index * 9 + 6));
    assert.notDeepEqual(rgb(unshared, 0), rgb(unshared, 3));
    assert.deepEqual(rgb(shared, 0), rgb(shared, 3));
    assert.deepEqual(rgb(shared, 2), rgb(unshared, 2));
    assert.deepEqual(rgb(shared, 5), rgb(unshared, 5));
    const offset = [-64, 2, -64, -64, 2, 64, 0, -62, 0];
    assert.deepEqual(geometry(first, offset, { shared: true }), geometry(first, offset, { shared: false }));
});

test("matched internal faces are hidden on the same plane and retained across planes", () => {
    const first = [64, 0, -64, 64, 0, 64, 64, -64, 0];
    const second = [-64, 0, -64, -64, 0, 64, -64, -64, 0];
    assert.equal(geometry(first, second, { shared: false }).length, 54);
    assert.equal(geometry(first, second, { shared: true }).length, 0);
    assert.equal(geometry(first, second, { shared: true, secondLevel: 1 }).length, 27);
});

test("multi-tile scenery merges using the anchor tile height", () => {
    const first = [128, 0, -64, 128, 0, 64, 128, -64, 0];
    const second = [-64, -64, -64, -64, -64, 64, -64, -128, 0];
    const height = x => Number(x === 1);
    assert.equal(geometry(first, second, { shared: true, width: 2, height }).length, 0);
    assert.equal(geometry(first, second, { shared: false, width: 2, height }).length, 54);
});

test("both map squares hide their shared face only when the border placement is loaded", () => {
    const type = {
        width: 1, length: 1, resize: [128, 128, 128], offset: [0, 0, 0],
        mergeNormals: true, recolor: {}, retexture: {},
    };
    const square = (x, tileX, edge) => ({
        square: [x, 50],
        types: { 1: type },
        models: { 1: { vertices: [edge, 0, -64, edge, 0, 64, edge, -64, 0],
            faces: [0, 1, 2, 80], materials: {} } },
        planes: [{ heights: Array(4096).fill(0), colors: Array(4096).fill(null),
            floorTextures: {}, overlays: {}, locations: [[1, tileX, 25, 10, 0, [1]]] }],
    });
    const west = square(50, 63, 64);
    const east = square(51, 0, -64);
    for (const [core, neighbor] of [[west, east], [east, west]]) {
        const noNeighbor = makeGeometry(core, 0, new Map(), () => 0);
        const border = collectBorderScenery(neighbor, core.square, 0);
        const joined = makeGeometry({ ...core, normalBorders: [border] }, 0, new Map(), () => 0);
        assert.equal(noNeighbor.geometry.length - noNeighbor.terrainEnd, 27);
        assert.equal(joined.geometry.length - joined.terrainEnd, 0);
    }
    const outside = square(51, 6, -64);
    assert.equal(collectBorderScenery(outside, west.square, 0), null);
});

test("untextured scenery sends packed HSL to the shader", () => {
    const face = [0, 0, 0, 128, 0, 0, 0, 0, 128];
    const vertices = geometry(face, face, { shared: false });
    // Cache HSL 80, native upward light 76, adjusted lightness (80 * 76) >> 7 = 47.
    assert.deepEqual(Array.from(vertices.slice(3, 6)), [-48, 0, 0]);
});

test("native scenery shading truncates directional light before adding ambient", () => {
    const points = [0, 0, 0, 1, 0, 0, 0, 0, 1];
    for (const [indices, smooth, flat] of [
        [[0, 1, 2], 76, 72],
        [[0, 2, 1], 52, 56],
    ]) {
        const vertices = points.map(n => n * 128);
        const faces = [...indices, 127];
        const light = data => data.light(64, 768, -50, -10, -50).faceColors1[0] >> 17;
        assert.equal(light(ModelData.fromMesh({vertices, faces})), smooth);
        assert.equal(light(ModelData.fromMesh({vertices, faces, flatFaces: {0:true}})), flat);
        const mirrored = ModelData.fromMesh({vertices, faces});
        mirrored.mirror();
        assert.equal(light(mirrored), smooth);
    }
});

test("cache loc borders include static neighbors before their squares stream and use bridged server planes", async () => {
    const { SceneBuilder } = await import("../web/rs/scene/SceneBuilder.js");
    const { Scene } = await import("../web/rs/scene/Scene.js");
    const smart = n => n < 128 ? [n] : [128 + (n >> 8), n & 255];
    const loc = (id, x, z, level) => [
        ...smart(id + 1), ...smart((level << 12 | x << 6 | z) + 1), 10 << 2, 0, 0,
    ];
    const reads = [];
    const locType = id => ({ models: {10: [id]}, squareType: () => ({mergeNormals: true}) });
    const builder = new SceneBuilder({
        async getLocData(x, z) {
            reads.push([x, z]);
            if (x === 51 && z === 50) return Uint8Array.from(loc(1, 0, 25, 1));
            // TSPS skips the outermost border tile.
            if (x === 49 && z === 50) return Uint8Array.from(loc(2, 58, 25, 0));
        },
    }, {load: locType});
    const span = Scene.MAP_SQUARE_SIZE + 2 * Scene.MAP_SQUARE_BORDER_SIZE;
    const bridges = new Uint8Array(span * span);
    bridges[(25 + 6) * span + 70] = 1;
    const square = {square: [50,50], terrainBorderBridges: bridges};
    const signal = new AbortController().signal;
    const cache = {1: {}, 2: {}, 3: {}};
    const staticBorder = await builder.buildLocBorders(square, {}, cache, signal);
    assert.equal(reads.length, 8);
    assert.deepEqual(staticBorder.locations, [[1, 64, 25, 10, 0, [1], 1, 1]]);
    assert.deepEqual(staticBorder.modelIds, [1]);
    const replaced = await builder.buildLocBorders(square, {
        extraLocs: [{x: 3264, y: 3225, level: 0, shape: 10, rotation: 0, locId: 3, replacedIds: [1]}],
        locOverrides: [{x: 3264, y: 3225, level: 0, shape: 10, rotation: 0, locId: 1}],
    }, cache, signal);
    assert.deepEqual(replaced.locations, [[3, 64, 25, 10, 0, [3], 3, 1]]);
});

test("an adjacent upper floor smooths the exported lower floor without hiding or emitting its neighbour", () => {
    const left = [64, 0, -64, 64, 0, 64, 0, -64, 0];
    const right = [-64, 0, -64, -64, 0, 64, 0, -64, 0];
    const upper = geometry(left, right, {shared:true, secondLevel:1});
    const sameLevel = geometry(left, right, {shared:true});
    assert.deepEqual(upper, sameLevel.slice(0,27));
    assert.notDeepEqual(upper, geometry(left, right, {shared:false, secondLevel:1}));
});

test("scene lights each tile immediately and a later packet cannot merge against converted models", async () => {
    const {Scene} = await import("../web/rs/scene/Scene.js");
    const scene = new Scene(4,8,8);
    function add(x, edge) {
        const model = ModelData.fromMesh({vertices:[edge,0,0,edge,-20,0,edge,0,32],faces:[0,1,2,80]});
        Object.assign(model,{ambient:64,contrast:768});
        scene.staticModels.set(x,model);
        scene.locations.push({level:0,x,y:2,type:22,models:[{modelKey:x}]});
    }
    add(3,64);
    add(1,64);
    const visit = scene.mergeTileGeometryNormals.bind(scene);
    scene.mergeTileGeometryNormals = (tile, ...args) => {
        if (tile.x > 1) assert.ok(scene.staticModels.get(1).faceColors3);
        visit(tile,...args);
    };
    scene.light(-50,-10,-50);
    const first = scene.staticModels.get(1);
    add(2,-64);
    scene.light(-50,-10,-50);
    assert.equal(scene.staticModels.get(1),first);
    assert.ok(first.faceColors3[0] >= 0);
    assert.ok(scene.staticModels.get(2).faceColors3[0] >= 0);
});
