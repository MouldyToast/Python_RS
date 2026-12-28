import { instanceHost, instanceProduct } from "./fixtures/instance.mjs";
import { Scene } from "../web/rs/scene/Scene.js";
import { SdMapDataLoader } from "../web/render/loader/SdMapDataLoader.js";
import assert from "node:assert/strict";
import test from "node:test";
import { SceneBuilder } from "../web/rs/scene/SceneBuilder.js";
import { loadInstanceScene, scheduleInstanceLocUpdate, clearInstance } from "../web/render/render/instance.js";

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
    // The next template is absent on both planes. It must not inherit
    // an overlay, underlay, bridge or rotation from the last source row.
    for (let level = 0; level < 2; level++) {
        for (const tiles of [scene.tileOverlays, scene.tileUnderlays, scene.tileRenderFlags, scene.tileRotations])
            assert.equal(tiles[level][36][10], 0);
    }
    assert.equal(scene.tileLightOcclusions[0][102][102], 127);
});

test("normal rebuild invalidates an in-flight instance terrain result", async () => {
    let finish, started;
    const queued = new Promise(resolve => { started = resolve; });
    const host = instanceHost(() => {
        started();
        return new Promise(resolve => { finish = resolve; });
    });
    const pending = loadInstanceScene(host, [], 400, 401);
    await queued;
    clearInstance(host);
    finish({});
    await pending;
    assert.equal(host.instanceTerrain, undefined);
});

test("instance locs use source orientation before footprint rotation and bridge flags at destination", async () => {
    const builder = new SceneBuilder(null, { load: () => ({ sizeX: 2, sizeY: 3 }) });
    const scene = new Scene(4, 104, 104);
    scene.tileRenderFlags[1][19][19] = 2;
    // ID 32768, source tile (2,3) on plane 2, shape 10 facing east.
    const data = Uint8Array.of(255, 255, 2, 160, 132, 41, 0, 0);
    for (let rotation = 0; rotation < 4; rotation++) {
        await builder.decodeInstanceLocs(scene, data, 1, 16, 16, 2, 0, 0, rotation);
    }
    assert.deepEqual(scene.locations.map(({x,y,rotation,collisionLevel}) => [x,y,rotation,collisionLevel]),
        [[18,19,1,1],[19,19,2,0],[19,19,3,0],[19,18,0,1]]);
    assert.ok(scene.locations.every(loc => loc.id === 32768 && loc.type === 10 && loc.level === 1));
    await builder.decodeInstanceLocs(scene, data, 1, 16, 16, 1, 0, 0, 0);
    await builder.decodeInstanceLocs(scene, data, 1, 100, 100, 2, 0, 0, 0);
    assert.equal(scene.locations.length, 4);
});

test("addLoc samples the rotated footprint on its height plane and selects paired models", async () => {
    const scene = new Scene(4, 104, 104);
    const builder = new SceneBuilder(null, { load: () => ({ sizeX: 2, sizeY: 3 }) });
    for (let x = 0; x <= 104; x++) {
        for (let y = 0; y <= 104; y++) scene.tileHeights[1][x][y] = -8 * (10 * x + y);
    }
    const shapes = [[2, [[2,5],[2,2]]], [4, [[4,1]]], [5, [[4,1]]], [6, [[4,5]]],
        [7, [[4,7]]], [8, [[4,5],[4,7]]], [10, [[10,1]]], [11, [[10,5]]], [22, [[22,1]]]];
    for (const [type, expected] of shapes) {
        await builder.addLoc(scene, 1, 10, 20, 42, type, 1, 0);
        const loc = scene.locations.at(-1);
        assert.deepEqual(loc.models.map(model => [model.type, model.rotation]), expected);
        assert.deepEqual([loc.entityX, loc.entityZ, loc.centerHeight], [1472, 2688, -1088]);
    }
    await builder.addLoc(scene, 1, 102, 102, 42, 10, 1, 0);
    assert.equal(scene.locations.at(-1).centerHeight, -9024);
});

test("addLoc constructs dynamic parts and preserves explicit sequence provenance", async () => {
    const scene = new Scene(4, 104, 104);
    const types = { 100: {seqId: 52, seqRandomStart: false}, 101: {transforms: [12, null]} };
    const builder = new SceneBuilder(null, {load: id => ({sizeX: 1, sizeY: 1, ...types[id]})});
    const add = async (id, shape, ...args) => {
        await builder.addLoc(scene, 1, 10, 20, id, shape, 1, 0, ...args);
        return scene.locations.at(-1).models;
    };
    const pair = await add(100, 2);
    assert.deepEqual(pair.map(e => [e.id,e.type,e.rotation,e.level,e.tileX,e.tileY,e.seqId,e.seqRandomStart]),
        [[100,2,5,1,10,20,52,false],[100,2,2,1,10,20,52,false]]);
    assert.equal(pair[0].seqOverride, undefined);
    assert.equal((await add(100, 10, 52))[0].seqOverride, 52);
    const stopped = (await add(101, 10, -1, false))[0];
    assert.deepEqual([stopped.seqId, stopped.seqOverride, stopped.seqRandomStartOverride], [-1,-1,false]);
    assert.equal((await add(101, 11))[0].type, 10);
    assert.equal((await add(23131, 10))[0].seqId, -1);
    assert.deepEqual(await add(23131, 9), [{type: 9, rotation: 1}]);
    assert.deepEqual(await add(102, 10), [{type: 10, rotation: 1}]);
});

test("static model construction shares a rotated mesh between placements and retries missing parts", async () => {
    const { LocModelLoader } = await import("../web/rs/config/loctype/LocModelLoader.js");
    const { ModelData } = await import("../web/rs/model/ModelData.js");
    const reads = [];
    let available = false;
    const loader = new LocModelLoader({async getModel(id) {
        reads.push(id);
        if (!available) return;
        const model = new ModelData();
        Object.assign(model, {verticesCount: 1, usedVertexCount: 1, faceCount: 1,
            verticesX: Int32Array.of(10), verticesY: Int32Array.of(-2), verticesZ: Int32Array.of(20),
            indices1: Int32Array.of(0), indices2: Int32Array.of(0), indices3: Int32Array.of(0),
            faceColors: Uint16Array.of(12), faceTextures: Int16Array.of(7)});
        return model;
    }});
    const loc = {sizeX: 1, sizeY: 1, models: {2: [42]}, resize: [256,128,64], offset: [8,1,4],
        recolor: [[12,16]], retexture: [[7,18]]};
    const builder = new SceneBuilder(null, {load: () => loc}, loader);
    const scene = new Scene(4, 104, 104);
    await builder.addLoc(scene, 0, 3, 4, 55, 2, 1, 0);
    assert.equal(scene.staticModels.size, 0);
    available = true;
    for (const x of [4,5]) await builder.addLoc(scene, 0, x, 4, 55, 2, 1, 0);
    assert.deepEqual(reads, [42,42,42,42]);
    const [mirrored, ordinary] = scene.locations[1].models.map(part => scene.staticModels.get(part.modelKey));
    assert.deepEqual([mirrored.verticesX[0],mirrored.verticesY[0],mirrored.verticesZ[0]], [-32,-1,-1]);
    assert.deepEqual([ordinary.verticesX[0],ordinary.verticesY[0],ordinary.verticesZ[0]], [-12,-1,-6]);
    assert.deepEqual([mirrored.faceColors[0],mirrored.faceTextures[0]], [16,18]);
    assert.deepEqual(scene.locations[1].models, scene.locations[2].models);
    const diagonal = await loader.getModel({models: {4: [42]}}, 4, 5);
    assert.deepEqual([diagonal.verticesX[0], diagonal.verticesZ[0], diagonal.hdUvOrientation],
        [-38, -66, 768]);
});

test("static lighting preserves packed HSL, texture brightness and signed alpha sentinels", async () => {
    const { ModelData } = await import("../web/rs/model/ModelData.js");
    const { LocModelLoader } = await import("../web/rs/config/loctype/LocModelLoader.js");
    function triangleFan() {
        const model = new ModelData();
        Object.assign(model, { verticesCount: 3, usedVertexCount: 3, faceCount: 6,
            verticesX: [0,128,0], verticesY: [0,0,0], verticesZ: [0,0,128],
            indices1: Array(6).fill(0), indices2: Array(6).fill(1), indices3: Array(6).fill(2),
            faceColors: Array(6).fill(320), faceRenderTypes: [0,1,0,0,0,0],
            faceTextures: [-1,-1,4,-1,4,-1], faceAlphas: [0,0,0,-2,-2,-1] });
        return model;
    }
    const loader = new LocModelLoader({ getModel: triangleFan });
    const type = { models: {10: [1]}, ambient: 6, contrast: 0 };
    const lit = await loader.getModel(type, 10, 0);
    const smooth = (82 << 17) | 297, flat = (78 << 17) | 295;
    assert.deepEqual([...lit.faceColors1], [smooth,flat,82,128,0,0]);
    assert.deepEqual([...lit.faceColors3], [smooth,-1,82,-1,-2,-2]);
    const deferred = await loader.getModel({...type, mergeNormals: true}, 10, 0);
    assert.equal(deferred.faceColors1, undefined);
    assert.deepEqual([deferred.ambient, deferred.contrast], [70,768]);
    assert.deepEqual(deferred.normals[0], {x: 0, y: -1280, z: 0, magnitude: 5});
});

test("instance placements contour one cached mesh independently on opposing slopes", async () => {
    const { ModelData } = await import("../web/rs/model/ModelData.js");
    const { LocModelLoader } = await import("../web/rs/config/loctype/LocModelLoader.js");
    let reads = 0;
    const loader = new LocModelLoader({ getModel() {
        reads++;
        return Object.assign(new ModelData(), { verticesCount: 3, usedVertexCount: 3,
            verticesX: Int32Array.of(-64,0,64), verticesY: Int32Array.of(0,-10,0),
            verticesZ: Int32Array.of(0,32,0) });
    }});
    const loc = {sizeX: 1, sizeY: 1, models: {10: [1411]}, contourGroundType: 1};
    const builder = new SceneBuilder(null, {load: () => loc}, loader);
    const scene = new Scene(4,104,104);
    scene.tileHeights[0][3].fill(-64);
    scene.tileHeights[0][6].fill(-64);
    for (const x of [2,6,10]) await builder.addLoc(scene,0,x,10,13,10,0,0);
    const [rising, falling, flat] = scene.locations.map(l => scene.staticModels.get(l.models[0].modelKey));
    assert.equal(reads,1);
    assert.deepEqual([...rising.contourVerticesY],[32,-10,-32]);
    assert.deepEqual([...falling.contourVerticesY],[-32,-10,32]);
    assert.equal(flat.contourVerticesY,undefined);
    assert.deepEqual([...flat.verticesY],[0,-10,0]);
    assert.equal(rising.faceColors1,falling.faceColors1);
});

test("Scene.light visits tile order, hides same-plane seam faces and retains upper-plane and paired-wall faces", async () => {
    const { ModelData } = await import("../web/rs/model/ModelData.js");
    function placement(scene, key, level, x, modelX, type, modelY = 0) {
        const model = Object.assign(new ModelData(), {
            verticesCount: 3, usedVertexCount: 3, faceCount: 1, ambient: 64, contrast: 768,
            verticesX: [modelX,modelX,modelX], verticesY: [modelY,modelY+32,modelY],
            verticesZ: [0,0,32], indices1: [0], indices2: [1], indices3: [2], faceColors: [320],
        });
        scene.staticModels.set(key, model);
        scene.locations.push({level, x, y: 1, type, sizeX: 1, sizeY: 1, models: [{modelKey: key}]});
        return model;
    }
    const scene = new Scene(4,8,8);
    const right = placement(scene, 2, 0, 2, -64, 22);
    const left = placement(scene, 1, 0, 1, 64, 22);
    scene.light(-50,-10,-50);
    for (const key of [1,2]) assert.equal(scene.staticModels.get(key).faceColors3[0], -2);
    assert.deepEqual([left.mergedNormals[0].magnitude,right.mergedNormals[0].magnitude], [2,2]);

    const upper = new Scene(4,8,8);
    for (const column of upper.tileHeights[1]) column.fill(-32);
    const above = placement(upper, 2, 1, 1, 0, 10, 32);
    placement(upper, 1, 0, 1, 0, 0);
    upper.light(-50,-10,-50);
    assert.equal(above.mergedNormals[0].magnitude, 2);
    for (const key of [1,2]) assert.ok(upper.staticModels.get(key).faceColors3[0] >= 0);

    const corner = new Scene(4,8,8);
    const side = placement(corner, 0, 0, 1, 0, 2);
    placement(corner, 1, 0, 1, 0, 2);
    corner.locations[0].models.push(corner.locations.pop().models[0]);
    corner.light(-50,-10,-50);
    assert.equal(side.mergedNormals[0].magnitude, 2);
    for (const key of [0,1]) assert.ok(corner.staticModels.get(key).faceColors3[0] >= 0);
});

test("instance loader resolves the observer's multiloc and preserves sequence provenance", async () => {
    const { ArchiveLocTypeLoader } = await import("../web/rs/config/loctype/LocTypeLoader.js");
    const { LocEntity } = await import("../web/rs/scene/entity/LocEntity.js");
    const files = new Map([
        // Varbit 607 selects 28914 or 29090. Both inherit sequence 2714.
        [34813, Uint8Array.of(77, 2, 95, 255, 255, 1, 112, 242, 113, 162, 24, 10, 154, 0)],
        [28914, Uint8Array.of(0)], [29090, Uint8Array.of(0)], [23131, Uint8Array.of(0)],
        [10, Uint8Array.of(92, 255, 255, 0, 12, 0, 11, 0, 255, 255, 24, 0, 20, 0)],
        [11, Uint8Array.of(24, 0, 21, 89, 0)],
    ]);
    const types = new ArchiveLocTypeLoader({getArchive: async () => files});
    await types.init();
    const resolve = async (id, seqOverride, sceneryVars) => {
        const parent = types.load(id);
        const scene = {locations: [{models: [new LocEntity(id, 10, 2, 1, 3, 4,
            seqOverride ?? parent.seqId, true, seqOverride)]}]};
        const builder = {locTypeLoader: types, async *buildInstanceSceneSteps() {return scene;}};
        const {locEntities} = await new SdMapDataLoader().load({sceneBuilder: builder},
            {instance: {templateChunks: []}, sceneryVars});
        return locEntities;
    };
    for (const [value, target] of [[0,28914],[1,29090]]) {
        const [resolved] = await resolve(34813, undefined, {varbits: {607: value}});
        assert.equal(resolved.interactId, target);
        assert.equal(resolved.entity.seqId, 2714);
        assert.equal(resolved.entity.id, 34813);
    }
    assert.deepEqual(await resolve(34813, undefined, {varbits: {607: 2}}), []);
    const [fallback] = await resolve(10, undefined, {varps: {12: 0}});
    assert.deepEqual([fallback.interactId, fallback.entity.seqId, fallback.entity.seqRandomStart], [11,21,false]);
    for (const seq of [-1,20]) assert.equal((await resolve(10, seq, {}))[0].entity.seqId, seq);
    const [swing] = await resolve(23131, undefined, {});
    assert.deepEqual([swing.entity.seqId,swing.entity.seqRandomStart], [497,false]);
    assert.deepEqual(swing.preparedOrigin, {tileX:3,tileY:4,shape:10});
    assert.equal((await resolve(23131,-1,{}))[0].preparedOrigin, undefined);
});

test("resolved rest models use the selected gate, parent footprint and map height plane", async () => {
    const {ArchiveLocTypeLoader} = await import("../web/rs/config/loctype/LocTypeLoader.js");
    const {LocEntity} = await import("../web/rs/scene/entity/LocEntity.js");
    const {addLocEntities} = await import("../web/render/loader/SdMapDataLoader.js");
    const files = new Map([
        [44598, Uint8Array.of(92, 255, 255, 1, 17, 172, 18, 0, 172, 20, 14, 2, 0)],
        [44052, Uint8Array.of(2, ...new TextEncoder().encode("Gate"), 0, 1, 1, 5, 229, 0, 14, 5, 0)],
        [44050, Uint8Array.of(30, ...new TextEncoder().encode("Open"), 0, 1, 1, 5, 229, 0, 0)],
        [1, Uint8Array.of(77, 255, 255, 0, 1, 0, 0, 2, 0)],
        [2, Uint8Array.of(1, 1, 0, 42, 0, 0)],
        [3, Uint8Array.of(2, ...new TextEncoder().encode("Gate"), 0, 1, 1, 0, 42, 0, 24, 0, 52, 0)],
    ]);
    const loader = new ArchiveLocTypeLoader({getArchive: async () => files});
    await loader.init();
    const scene = new Scene(4,16,16);
    for (let x = 0; x <= 16; x++) scene.tileHeights[1][x].fill(-x * 8);
    const entities = [44598,1,3].map(id => new LocEntity(id,0,0,1,4,5,id === 3 ? 52 : -1,true));
    scene.locations = entities.map(entity => ({models: [entity]}));
    const requests = [];
    const locModelLoader = {seqTypeLoader: {get: () => undefined}, getModelAnimated(type, shape, rotation, seqId, frame, contour) {
        requests.push([type.id, shape, rotation, seqId, frame, contour.entityX, contour.entityY]);
        assert.equal(contour.heightMap,scene.tileHeights[1]);
        return {verticesCount: 3};
    }};
    await addLocEntities(scene,{locTypeLoader:loader,locModelLoader},{varps: {273:0}});
    assert.deepEqual(requests, [[44052,0,0,-1,-1,640,-40],[2,0,0,-1,-1,576,-36]]);
    assert.equal(scene.doorSceneModels[0].interactId,44052);
    assert.equal(scene.sceneModels[0].interactId,2);
});

test("diagonal rest poses rotate a detached lit mesh once per request", async () => {
    const {LocModelLoader} = await import("../web/rs/config/loctype/LocModelLoader.js");
    const {ModelData} = await import("../web/rs/model/ModelData.js");
    let reads = 0;
    const source = Object.assign(new ModelData(), {verticesCount:1,usedVertexCount:1,
        verticesX:Int32Array.of(128),verticesY:Int32Array.of(7),verticesZ:Int32Array.of(0)});
    const loader = new LocModelLoader({getModel() {reads++; return source;}});
    const type = {id:42,models:{10:[1]},mergeNormals:true};
    const build = () => loader.getModelAnimated(type,10,4,-1,-1);
    const first = await build(), second = await build();
    assert.equal(reads,1);
    assert.deepEqual([first.verticesX[0],first.verticesZ[0],first.hdUvOrientation],[90,-91,256]);
    assert.deepEqual(second.verticesX,first.verticesX);
    assert.notEqual(second.verticesX,first.verticesX);
    assert.equal(source.verticesX[0],128);
    assert.ok(first.faceColors1 instanceof Int32Array);
});

test("instance placements bake one ordered frame group and append the non-looping rest pose", async () => {
    const { LocEntity } = await import("../web/rs/scene/entity/LocEntity.js");
    const { addLocEntities } = await import("../web/render/loader/SdMapDataLoader.js");
    const make = (x, rotation) => ({models: [new LocEntity(42,10,rotation,0,x,3,478,true)]});
    const scene = {locations: [make(1,1),make(2,1),make(3,2)]};
    const requests = [];
    const builder = {
        locTypeLoader: {load: id => ({id,seqId:478,models:{10:[123]}})},
        locModelLoader: {
            seqTypeLoader: {get: () => ({frameIds:[100,101],frameLengths:[4,7],frameStep:-1})},
            getModelAnimated(type, shape, rotation, seqId, index) {
                requests.push([rotation,seqId,index]);
                return {faceCount:4, faceColors3:[0,0,-2,0], faceAlphas:[0,-1,0,2], faceRenderPriorities:[0,2,0,1]};
            },
        },
    };
    await addLocEntities(scene,builder);
    assert.deepEqual(requests,[[1,478,0],[1,478,1],[1,-1,0],[2,478,0],[2,478,1],[2,-1,0]]);
    assert.deepEqual(scene.locAnimatedGroups.map(group => group.locs.length),[2,1]);
    const {frames,framesAlpha} = scene.locAnimatedGroups[0].anim;
    assert.deepEqual(frames, [[0,3,1],[36,3,1],[72,3,1]]);
    assert.deepEqual(framesAlpha, [[12,6,1],[48,6,1],[84,6,1]]);
    assert.deepEqual(scene.locAnimationGeometry.models[1].faces,[3,1]);
    assert.deepEqual(scene.locAnimatedGroups[1].anim.frames[0],[108,3,1]);
    assert.equal(scene.locAnimatedGroups[0].anim.baseFrame,2);
    assert.deepEqual(scene.locAnimatedGroups[0].anim.frameLengths,[4,7]);
});

test("deck helm idle frames retain their cache cadence with scenery smoothing enabled", async () => {
    const { LocEntity } = await import("../web/rs/scene/entity/LocEntity.js");
    const { addLocEntities } = await import("../web/render/loader/SdMapDataLoader.js");
    const idleSequences = [[13334, 6, 10], [13345, 4, 30], [13356, 4, 30]];
    const activeSequence = [13336, 6, 10];
    const sequences = new Map();
    const scene = {locations: []};
    for (const [seqId, count, delay] of [...idleSequences, activeSequence]) {
        sequences.set(seqId, {
            frameIds: Array.from({length: count}, (_, frame) => frame),
            frameLengths: Array(count).fill(delay),
            frameStep: count,
        });
        scene.locations.push({models: [new LocEntity(seqId, 10, 0, 1, 3, 4, seqId, false)]});
    }
    const builder = {
        locTypeLoader: {load: id => ({id, models: {10: [1]}})},
        locModelLoader: {
            seqTypeLoader: {get: id => sequences.get(id)},
            getModelAnimated: () => ({faceCount: 1, faceColors3: [0]}),
        },
    };
    await addLocEntities(scene, builder, {}, undefined, new Set(), true);
    for (const [index, [, count, delay]] of idleSequences.entries()) {
        const {anim} = scene.locAnimatedGroups[index];
        assert.deepEqual(anim.sourceFrames, Array.from({length: count}, (_, frame) => frame));
        assert.deepEqual(anim.frameLengths, Array(count).fill(delay));
        assert.equal(anim.frameStep, count);
    }
    const {anim: active} = scene.locAnimatedGroups.at(-1);
    assert.equal(active.frames.length, 24);
    assert.equal(active.frameLengths.reduce((total, length) => total + length), 60);
});

test("roof overhang frames reverse the winding of each transparent texture face", async () => {
    const {SceneBuffer} = await import("../web/render/buffer/SceneBuffer.js");
    const {isRoofLocModelType} = await import("../web/render/loc/SceneLocs.js");
    const buffer = new SceneBuffer(new Set([7]));
    const model = {faceCount:2,faceColors3:[0,0],faceTextures:[7,-1],faceAlphas:[0,1]};
    assert.deepEqual([11,12,21,22].map(isRoofLocModelType),[false,true,true,false]);
    assert.deepEqual(buffer.addModelAnimFrame(model,false,undefined,true),[0,6,1]);
    assert.deepEqual(buffer.addModelAnimFrame(model,true,undefined,true),[24,6,1]);
    assert.deepEqual(buffer.models.map(span => span.faces),[[1],[0]]);
    assert.deepEqual(buffer.indices.toArray(),[0,1,2,2,1,0,3,4,5,5,4,3]);
});

test("one root upload holds the old view through failure, exit mid-upload and rapid re-entry", async () => {
    const jobs = [];
    const host = instanceHost(async (op, input) => {
        jobs.push(op);
        if (input.instance.regionX === 405) throw new Error("failed load");
        return instanceProduct((input.instance.regionX - 6) * 8);
    });
    let clears = 0;
    host.mapManager = {clearMaps() { clears++; }};
    host.renderer.pendingLocReloadMaps = new Map([["50,50", {group:"door"}]]);
    await loadInstanceScene(host, [], 403, 403);
    assert.equal(host.renderer.pendingLocReloadMaps.size, 0);
    const previous = host.instanceTerrain;
    assert.equal(previous.meshes.size, 1);
    const square = previous.meshes.get("instance");
    assert.equal(square.getLocalTileSpan(), 104);
    assert.equal(square.x, 3176);
    assert.deepEqual(jobs, ["instance-terrain"]);
    await assert.rejects(loadInstanceScene(host, [], 405, 403), /failed load/);
    assert.equal(await host.instance.ready.promise, false);
    assert.equal(host.instanceTerrain, previous);
    const queued = Promise.withResolvers();
    const draw = host.uploadHost.scheduleDraw;
    host.uploadHost.scheduleDraw = queued.resolve;
    const loading = loadInstanceScene(host, [], 406, 403);
    await queued.promise;
    assert.equal(clears, 1);
    assert.equal(host.instanceTerrain, previous);
    clearInstance(host);
    host.uploadHost.scheduleDraw = draw;
    const reentry = loadInstanceScene(host, [], 403, 403);
    await Promise.all([loading, reentry]);
    assert.equal(host.instanceTerrain.meshes.get("instance").x, 3176);
    assert.deepEqual(host.released, [square.heightMapTexture]);
    clearInstance(host);
    clearInstance(host);
    assert.equal(new Set(host.released).size, 2);
    assert.equal(host.released.length, 2);
});

test("refreshing an instance accepts a usable build and discards a late older build", async () => {
    const requests = [], installed = [];
    const host = instanceHost(() => new Promise(resolve => requests.push(resolve)));
    host.scheduleDraw = () => { if (host.instance) installed.push(host.instance.applied); };
    const template = [];
    const builds = Array.from({length: 3}, () => loadInstanceScene(host, template, 804, 10));
    await new Promise(resolve => setTimeout(resolve, 0));
    requests[0](instanceProduct(6384, 32));
    await builds[0];
    assert.equal(await host.instance.ready.promise, true);
    requests[2](instanceProduct(6384, 32));
    await builds[2];
    requests[1](instanceProduct(6384, 32));
    await builds[1];
    assert.deepEqual(installed, [1, 3]);
    assert.equal(host.released.length, 1);
    clearInstance(host);
});

test("narrow edits refresh only their resident group and discard superseded worker data", async () => {
    const requests = [], installed = [];
    const host = instanceHost((operation, input, signal) => {
        assert.equal(operation, "instance-terrain");
        if (!input.locUpdate) return instanceProduct();
        const result = Promise.withResolvers();
        requests.push({input, signal, result});
        return result.promise;
    });
    await loadInstanceScene(host, [], 403, 403);
    const square = host.instanceTerrain.meshes.get("instance");
    const heights = square.heightMapTextureData;
    square.locTracks = [{geometryKey: "fire"}];
    square.refreshLocGeometry = data => installed.push(data);
    square.refreshDoorGeometry = data => installed.push(data);
    const batch = new Map([["50,50", {group: "loc"}]]);
    const stale = scheduleInstanceLocUpdate(host, batch);
    const current = scheduleInstanceLocUpdate(host, batch);
    assert(requests[0].signal.aborted);
    assert.deepEqual([...requests[1].input.residentAnimations], ["fire"]);
    assert.equal(requests[1].input.locUpdate, "loc");
    const fresh = instanceProduct(), door = instanceProduct();
    requests[1].result.resolve(fresh);
    await current;
    requests[0].result.resolve(instanceProduct());
    await stale;
    const opened = scheduleInstanceLocUpdate(host, new Map([["51,51", {group: "door"}]]));
    assert.equal(requests[2].input.locUpdate, "door");
    requests[2].result.resolve(door);
    await opened;
    assert.equal(host.instanceTerrain.meshes.get("instance"), square);
    assert.equal(square.heightMapTextureData, heights);
    const leaving = scheduleInstanceLocUpdate(host, batch);
    clearInstance(host);
    requests[3].result.resolve(instanceProduct());
    await leaving;
    assert.deepEqual(installed, [fresh.data, door.data]);
    assert(requests[3].signal.aborted);
});

test("instance loc animation refresh retains resident poses and releases removed groups", async () => {
    const {WebGLMapSquare} = await import("../web/render/WebGLMapSquare.js");
    const {LocAnimated} = await import("../web/render/loc/LocAnimated.js");
    const released = [];
    const host = {createBuffer: () => ({}), releaseBuffer: buffer => released.push(buffer)};
    const square = Object.assign(Object.create(WebGLMapSquare.prototype),
        {host, locTracks: [], locBuffers: new Map(), sceneryAnimations: []});
    const packed = () => ({vertices: new Float32Array(9), frames: [], durations: [40, 60], looping: true,
        loopStart: 0, min: [0, 0, 0], max: [1, 1, 1]});
    const animation = geometryKey => ({geometryKey, packed: packed(), level: 0, offset: [0, 0, 0],
        locsAnimated: [{id: 24970, seqId: 478, frame: 0}]});
    square.installInstanceLocTracks([animation("fire"), animation("removed")], 0);
    const [fire, removed] = square.locTracks;
    const {started} = fire;
    LocAnimated.update(fire, started + 1);
    const frame = fire.frame;
    square.installInstanceLocTracks([{geometryKey: "fire", resident: true}], 0);
    assert.equal(square.locTracks[0], fire);
    assert.equal(square.locTracks[0].started, started);
    assert.deepEqual(released, [removed.buffer]);
    LocAnimated.update(fire, started + 41);
    assert.notEqual(square.locsAnimated[0].frame, frame);
});

test("a mixed instance loc batch waits for the full rebuild and is cancelled on exit", async t => {
    t.mock.timers.enable({apis: ["setTimeout"]});
    const host = {
        instance: {applied: 1, pending: 0, sampledLocUpdates: true,
            controller: new AbortController(), ready: Promise.withResolvers()},
        instanceTerrain: {meshes: new Map([["50,50", {delete() {}}]])},
        workerPool: {queueLoad() { assert.fail("a cancelled instance rebuild reached the worker"); }},
    };
    const batch = new Map([["50,50", {group: "loc"}], ["51,50", {group: "door"}]]);
    await scheduleInstanceLocUpdate(host, batch);
    assert.notEqual(host.instance.locRebuildTimer, undefined);
    assert.equal(host.instance.locReload, undefined);
    clearInstance(host);
    t.mock.timers.tick(200);
});

test("a failed initial upload can retry the same palette and detach all map references", async () => {
    const palette = [];
    const host = instanceHost(async () => instanceProduct());
    host.mapManager = {terrain: new Map(), visibleMaps: [], clearMaps() {}};
    host.uploadMaterials = () => { throw new Error("lost upload"); };
    await assert.rejects(loadInstanceScene(host, palette, 403, 403), /lost upload/);
    assert.equal(await host.instance.ready.promise, false);
    host.uploadMaterials = () => {};
    const retry = loadInstanceScene(host, palette, 403, 403);
    assert.equal(await host.instance.ready.promise, true);
    await retry;
    host.mapManager.visibleMaps.push(host.mapManager.renderMeshes.get("instance"));
    clearInstance(host);
    assert.equal(host.mapManager.renderMeshes, host.mapManager.terrain);
    assert.equal(host.mapManager.renderMeshes.has("instance"), false);
    assert.deepEqual(host.mapManager.visibleMaps, []);
    assert.equal(host.released.length, 1);
});
