import test from "node:test";
import assert from "node:assert/strict";
import { SdMapDataLoader } from "../web/render/loader/SdMapDataLoader.js";
import { coversGround, floorCoverage } from "../web/render/loader/FloorCover.js";
import { drawTerrain, filterSceneryRanges } from "../web/render/render/draw2.js";

function fixture() {
    const planes = Array.from({length: 4}, () => ({
        heights: new Int32Array(4096), colors: Array(4096).fill(null), floorTextures: {},
        renderFlags: {}, overlays: {}, locations: [],
    }));
    const ground = planes[0];
    ground.locations.push([1, 2, 3, 22, 0, [1]]);
    ground.colors[131] = ground.colors[132] = 0x505050;
    ground.heights[195] = 16;
    const type = {width: 1, length: 1, interactive: false, clipType: 0, contourGround: true, groundConforming: true,
        resize: [128, 128, 128], offset: [0, 0, 0], recolor: {}, retexture: {}};
    const model = {vertices: [-64,0,-64, 64,0,-64, 64,0,64, -64,0,64], faces: [0,1,2,5400, 0,2,3,5401]};
    return {scene: {square: [0, 0], planes, types: {1: type}, models: {1: model}},
        level: 0, layers: new Map(), heights: new Map(), allPlanes: true};
}

function submit(mesh, scenery, visible = true, distance = 0) {
    const point = {x: distance, y: 0}, map = {...mesh, x: 0, z: 0};
    const commands = filterSceneryRanges(scenery, () => visible, undefined, {map, point, lodDistance: 20});
    const indices = [];
    const gl = {drawElements(mode, count, type, offset) {
        indices.push(...mesh.indices.slice(offset / 4, offset / 4 + count));
    }};
    drawTerrain(gl, map, point, 90, () => true, 20, 3, undefined, undefined, undefined, 0, floorCoverage(commands));
    return indices;
}

test("solid floor selects only uncovered indices with a matching visible full-detail draw", () => {
    const loader = new SdMapDataLoader(), input = fixture();
    const mesh = loader.buildGeometry(input);
    const all = Array.from(mesh.indices.slice(0, 12));
    assert.equal(mesh.drawRanges[0].elements, 12);
    const pick = 3 * 64 + 2;
    assert.equal(mesh.terrainPickTileOffsets[pick + 1] - mesh.terrainPickTileOffsets[pick], 2);
    assert.deepEqual(submit(mesh, mesh), all.slice(6));
    assert.deepEqual(submit(mesh, mesh, false), all);
    assert.deepEqual(submit(mesh, mesh, true, 40), all);
    assert.deepEqual(submit(mesh, structuredClone(mesh)), all.slice(6));
    const update = {...input, locUpdate: "loc"};
    assert.deepEqual(submit(mesh, loader.buildGeometry(update)), all.slice(6));
    input.scene.planes[0].locations[0][2] = 4;
    assert.deepEqual(submit(mesh, loader.buildGeometry(update)), all);
    input.scene.planes[0].locations.length = 0;
    assert.deepEqual(submit(mesh, loader.buildGeometry(update)), all);
});

test("overlays, flags, bridges, cutouts, dynamic scenery and special scenes keep their terrain", () => {
    for (const change of [
        (p) => p.overlays[131] = [0x226633, null, 0, 0],
        (p) => p.renderFlags[131] = 1,
        (p, t, i) => i.scene.planes[1].renderFlags[131] = 2,
        (p, t, i) => i.scene.models[1].faceOpacities = {1: 100},
        (p, t, i) => i.scene.models[1].faces.length = 4,
        (p, t) => t.interactive = true,
        (p, t) => t.multiloc = {},
        (p, t) => t.seqId = 7,
        (p, t, i) => i.instance = true,
        (p, t, i) => i.worldEntity = true,
        (p, t, i) => i.farOnly = true,
    ]) {
        const input = fixture();
        change(input.scene.planes[0], input.scene.types[1], input);
        const mesh = new SdMapDataLoader().buildGeometry(input);
        assert.ok(!mesh.drawRanges.some(r => r.uncovered), String(change));
        assert.ok(!mesh.sceneryDrawRanges.full.some(r => r.native.floorCover), String(change));
    }
});

test("equal area cannot disguise overlap, missing faces or mismatched edge heights", () => {
    const sheet = {verticesCount: 4, verticesX: [-64,64,64,-64], verticesZ: [-64,-64,64,64],
        verticesY: [0,0,0,0], faceCount: 2, faceColors3: [1,1], indices1: [0,0], indices2: [1,2], indices3: [2,3]};
    const eligible = changes => coversGround({...sheet, ...changes}, 0, 0, 0, () => 0);
    assert.ok(eligible({}));
    for (const changes of [{indices2: [1,1]}, {faceColors3: [1,-2]}, {faceTextures: [-1,0]},
        {faceAlphas: [1,0]}, {contourVerticesY: [0,-1,0,0]}, {verticesX: [-64,65,64,-64]}]) {
        assert.equal(eligible(changes), false);
    }
});
