import { Scene } from "../web/rs/scene/Scene.js";
import { SdMapDataLoader } from "../web/render/loader/SdMapDataLoader.js";
import assert from "node:assert/strict";
import test from "node:test";
import { SceneBuilder } from "../web/rs/scene/SceneBuilder.js";
import { loadInstanceScene, clearInstance } from "../web/render/render/instance.js";

test("source rows, plane, rotated overlays and relative destination heights", async () => {
    const bytes = [];
    for (let level = 0; level < 4; level++) {
        for (let x = 0; x < 64; x++) {
            for (let y = 0; y < 64; y++) {
                if (level === 2 && x === 10 && y === 19) bytes.push(0, 8, 0, 12, 0, 51, 0, 85, 0, 1, 9);
                else bytes.push(0, 1, 3);
            }
        }
    }
    const reads = [];
    const builder = new SceneBuilder({
        getTerrainData(x, y) { reads.push([x, y]); return Uint8Array.from(bytes); },
        getLocData() {},
    });
    const chunks = Array.from({ length: 4 }, () => Array.from({ length: 13 }, () => Array(13).fill(-1)));
    const expected = [[2, 3], [3, 5], [5, 4], [4, 2]];
    for (let r = 0; r < 4; r++) {
        chunks[0][r][1] = 0;
        chunks[1][r][1] = (2 << 24) | (1 << 14) | (2 << 3) | (r << 1);
    }
    const scene = await new SdMapDataLoader().load({sceneBuilder: builder}, {instance: {templateChunks: chunks}});
    assert.deepEqual(reads, [[0, 0]]);
    for (const [r, [dx, dy]] of expected.entries()) {
        const x = 8 * r + dx, y = 8 + dy;
        assert.equal(scene.tileHeights[1][x][y], -96);
        assert.equal(scene.tileOverlays[1][x][y], 12);
        assert.equal(scene.tileUnderlays[1][x][y], 4);
        assert.equal(scene.tileRenderFlags[1][x][y], 2);
        assert.equal(scene.tileRotations[1][x][y], (2 + r) & 3);
    }
    assert.equal(scene.tileLightOcclusions[0][102][102], 127);
});

test("normal rebuild invalidates an in-flight instance terrain result", async () => {
    let finish, started;
    const queued = new Promise(resolve => { started = resolve; });
    const host = {workerPool: {queueLoad() {
        started();
        return new Promise(resolve => { finish = resolve; });
    }}};
    const pending = loadInstanceScene(host, [], 400, 401);
    await queued;
    clearInstance(host);
    finish({});
    await pending;
    assert.equal(host.instanceTerrain, undefined);
});

test("instance locs use source orientation before footprint rotation and bridge flags at destination", () => {
    const builder = new SceneBuilder(null, { load: () => ({ sizeX: 2, sizeY: 3 }) });
    const scene = new Scene(4, 104, 104);
    scene.tileRenderFlags[1][19][19] = 2;
    // ID 32768, source tile (2,3) on plane 2, shape 10 facing east.
    const data = Uint8Array.of(255, 255, 2, 160, 132, 41, 0, 0);
    for (let rotation = 0; rotation < 4; rotation++) {
        builder.decodeInstanceLocs(scene, data, 1, 16, 16, 2, 0, 0, rotation);
    }
    assert.deepEqual(scene.locations.map(({x,y,rotation,collisionLevel}) => [x,y,rotation,collisionLevel]),
        [[18,19,1,1],[19,19,2,0],[19,19,3,0],[19,18,0,1]]);
    assert.ok(scene.locations.every(loc => loc.id === 32768 && loc.type === 10 && loc.level === 1));
    builder.decodeInstanceLocs(scene, data, 1, 16, 16, 1, 0, 0, 0);
    builder.decodeInstanceLocs(scene, data, 1, 100, 100, 2, 0, 0, 0);
    assert.equal(scene.locations.length, 4);
});

test("addLoc samples the rotated footprint on its height plane and selects paired models", () => {
    const scene = new Scene(4, 104, 104);
    const builder = new SceneBuilder(null, { load: () => ({ sizeX: 2, sizeY: 3 }) });
    for (let x = 0; x <= 104; x++) {
        for (let y = 0; y <= 104; y++) scene.tileHeights[1][x][y] = -8 * (10 * x + y);
    }
    const shapes = [[2, [[2,5],[2,2]]], [4, [[4,1]]], [5, [[4,1]]], [6, [[4,5]]],
        [7, [[4,7]]], [8, [[4,5],[4,7]]], [10, [[10,1]]], [11, [[10,5]]], [22, [[22,1]]]];
    for (const [type, expected] of shapes) {
        builder.addLoc(scene, 1, 10, 20, 42, type, 1, 0);
        const loc = scene.locations.at(-1);
        assert.deepEqual(loc.models.map(model => [model.type, model.rotation]), expected);
        assert.deepEqual([loc.entityX, loc.entityZ, loc.centerHeight], [1472, 2688, -1088]);
    }
    builder.addLoc(scene, 1, 102, 102, 42, 10, 1, 0);
    assert.equal(scene.locations.at(-1).centerHeight, -9024);
});

test("addLoc constructs dynamic parts and preserves explicit sequence provenance", () => {
    const scene = new Scene(4, 104, 104);
    const types = { 100: {seqId: 52, seqRandomStart: false}, 101: {transforms: [12, null]} };
    const builder = new SceneBuilder(null, {load: id => ({sizeX: 1, sizeY: 1, ...types[id]})});
    const add = (id, shape, ...args) => {
        builder.addLoc(scene, 1, 10, 20, id, shape, 1, 0, ...args);
        return scene.locations.at(-1).models;
    };
    const pair = add(100, 2);
    assert.deepEqual(pair.map(e => [e.id,e.type,e.rotation,e.level,e.tileX,e.tileY,e.seqId,e.seqRandomStart]),
        [[100,2,5,1,10,20,52,false],[100,2,2,1,10,20,52,false]]);
    assert.equal(pair[0].seqOverride, undefined);
    assert.equal(add(100, 10, 52)[0].seqOverride, 52);
    const stopped = add(101, 10, -1, false)[0];
    assert.deepEqual([stopped.seqId, stopped.seqOverride, stopped.seqRandomStartOverride], [-1,-1,false]);
    assert.equal(add(101, 11)[0].type, 10);
    assert.equal(add(23131, 10)[0].seqId, -1);
    assert.deepEqual(add(23131, 9), [{type: 9, rotation: 1}]);
    assert.deepEqual(add(102, 10), [{type: 10, rotation: 1}]);
});
