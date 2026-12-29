import {LocModelLoader} from "../web/rs/config/loctype/LocModelLoader.js";
import assert from "node:assert/strict";
import test from "node:test";

import { ArchiveLocTypeLoader } from "../web/rs/config/loctype/LocTypeLoader.js";
import { PlayerModelLoader } from "../web/rs/config/player/PlayerModelLoader.js";
import { ModelData, renderMesh } from "../web/rs/model/ModelData.js";

test("rev 243 multilocs and extended loc opcodes preserve the subsequent model fields", async () => {
    const fixtures = new Map();
    for (const [opcode, extra] of [
        [77, [1, 1, 2, 255, 255]],
        [92, [0x23, 0x45, 1, 1, 2, 255, 255]],
        [97, [1, 1, 0, 2, 255, 255, 255]],
        [98, [1, 0x23, 0x45, 1, 1, 0, 2, 255, 255, 255]],
    ]) {
        fixtures.set(opcode, Uint8Array.of(opcode, 255, 255, 0, 1, ...extra, 1, 1, 0x12, 0x34, 10, 40, 1, 0, 2, 0, 3, 0));
    }
    for (const [opcode, length] of [[93, 6], [95, 1], [96, 1], [100, 2], [101, 13], [102, 14]]) {
        const option = opcode >= 100 ? [79, 112, 116, 105, 111, 110, 0] : [];
        fixtures.set(opcode, Uint8Array.of(opcode, ...new Uint8Array(length), ...option, 29, 249, 0));
    }
    const loader = new ArchiveLocTypeLoader({getArchive: async () => fixtures});
    await loader.init();
    for (const [opcode, variant, fallback] of [[77, 0x102, null], [92, 0x102, 0x2345],
        [97, 0x10002, null], [98, 0x10002, 0x12345]]) {
        const loc = loader.load(opcode);
        assert.deepEqual(loc.models, {10: [0x1234]});
        assert.deepEqual(loc.recolor, [[2, 3]]);
        assert.deepEqual(loc.squareType().multiloc, {varbit: null, varp: 1, variants: [variant, null], fallback});
    }
    for (const opcode of [93, 95, 96, 100, 101, 102]) assert.equal(loader.load(opcode).ambient, -7);
});

function triangleBytes(transparency = 0) {
    const footer = [0, 3, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 1, 0, 3, 0, 0, 0, 0, 255, 253];
    return Int8Array.of(0, 1, 4, 1, transparency, 64, 65, 65, 0x15, 0x18, 65, 65, ...footer);
}

function triangle(transparency) {
    return ModelData.decode(triangleBytes(transparency));
}

test("signed alpha distinguishes flat translucent and hidden model faces", () => {
    const flat = renderMesh(triangle(254));
    assert.deepEqual(flat.flatFaces, {0: true});
    assert.deepEqual(flat.faceOpacities, {0: 2});
    const hidden = renderMesh(triangle(255));
    assert.deepEqual(hidden.hiddenFaces, {0: true});
    assert.equal(hidden.faceOpacities, undefined);
});

test("default player kits retain their draw layers and order torso faces by priority", async () => {
    const loader = new PlayerModelLoader({
        load: async part => ({modelIds: part === 2 ? [2, 7] : [part], recolors: [], retextures: []}),
    }, {
        getModel: async id => {
            const model = triangle();
            model.faceRenderPriorities = Int8Array.of(id === 7 ? 4 : 2);
            return model;
        },
    });
    const mesh = await loader.buildStaticModelFromEquipment("default~0~0,1,2,3,4,5,6");
    // Torso (two models), arms, legs, hair, hands, feet and jaw.
    assert.deepEqual([...mesh.faceRenderLayers], [0, 3, 7, 0, 7, 7, 0, 7]);
    assert.deepEqual([...mesh.facePriorities], [2, 4, 2, 2, 2, 2, 2, 2]);
});

test("worn models use kit coverage, ordered recolors, transforms and cape priorities", async () => {
    const loaded = [];
    const objects = new Map([
        [100, {wearPos: 4, wearPos2: 6, maleModel: 100, resizeX: 64, resizeY: 128, resizeZ: 128,
            maleOffset: 2, recolorFrom: [5400, 61], recolorTo: [61, 33]}],
        [101, {wearPos: 1, maleModel: 101, resizeX: 128, resizeY: 128, resizeZ: 128}],
        [102, {wearPos: 2, maleModel: 102, resizeX: 128, resizeY: 128, resizeZ: 128}],
    ]);
    const loader = new PlayerModelLoader({
        load: async id => ({modelIds: [id], recolors: [], retextures: []}),
    }, {
        getModel: async id => {
            loaded.push(id);
            const model = triangle();
            model.verticesX[0] = -4;
            if (id === 101) model.faceRenderPriorities = Int8Array.of(5);
            return model;
        },
    }, {load: async id => objects.get(id)});

    const mesh = await loader.buildStaticModelFromEquipment("-1,101,102,-1,100~0~0,1,2,3,4,5,6");
    assert.deepEqual(loaded.sort((a, b) => a - b), [0, 1, 4, 5, 6, 100, 101, 102]);
    assert.deepEqual([...mesh.faceRenderLayers], [7, 5, 0, 0, 7, 7, 0, 7]);
    assert.equal(mesh.faces[2 * 4 + 3], 33);
    const bodyVertex = mesh.faces[2 * 4] * 3;
    assert.deepEqual(mesh.vertices.slice(bodyVertex, bodyVertex + 3), [-4, 2, 0]);
});

test("the earliest composition slot owns shared vertices, weights and face order", async () => {
    const loader = new PlayerModelLoader({
        load: id => ({modelIds: [id], recolors: [], retextures: []}),
    }, {
        async getModel(id) {
            if (id === 10) await new Promise(resolve => setImmediate(resolve));
            const model = triangle(id);
            model.vertexSkins = Int32Array.of(id, id, id);
            model.animMayaGroups = [[id], [id], [id]];
            model.animMayaScales = [[255], [255], [255]];
            model.priority = id - 4;
            model.faceBias = Int8Array.of(id - 10);
            if (id === 12) model.faceSkins = Int32Array.of(9);
            model.faceTextures = Int16Array.of(5);
            return model;
        },
    }, {load: () => ({
        wearPos: 3, wearPos2: 6, wearPos3: 11, maleModel: 99,
        femaleModel: 10, femaleModel1: 11, femaleModel2: 12, femaleOffset: 0,
        retextureFrom: [5], retextureTo: [6],
    })});
    // Slot 4 is resolved already. Ignore the item's normal wear position.
    const mesh = await loader.buildStaticModelFromEquipment("-1,-1,-1,-1,42~1~13,1,2,3,-1,-1,-1");
    assert.deepEqual(mesh.skins, [10, 10, 10]);
    assert.deepEqual(mesh.boneWeights, [[[10, 255]], [[10, 255]], [[10, 255]]]);
    assert.deepEqual(mesh.faceSkins, [0, 0, 9, 0]);
    assert.deepEqual(mesh.faceAlphas, [10, 11, 12, 13]);
    // Merging fixed priorities into an array must not invent ordinary trim layers.
    assert.deepEqual([...mesh.faceRenderLayers], [0, 0, 0, 7]);
    assert.deepEqual([...mesh.facePriorities], [6, 7, 8, 9]);
    assert.deepEqual([...mesh.faceBias], [0, 1, 2, 3]);
    assert.deepEqual(Object.values(mesh.materials).map(m => m[0]), [6, 6, 6, 5]);
});

test("missing multipart data rejects the whole pose and retries without a substitute kit", async () => {
    let ready = false;
    const loader = new PlayerModelLoader({
        load: () => ({modelIds: [10, 11], recolors: [[5400, 6798]], retextures: []}),
    }, {getModel(id) {
        if (id === 11 && !ready) return;
        const model = triangle();
        model.priority = 10;
        if (id === 11) model.vertexSkins = Int32Array.of(7, 7, 7);
        return model;
    }});
    const key = "default~1~-1,-1,5,-1,-1,-1,-1~8,0,0,0,0";
    await assert.rejects(loader.buildStaticModelFromEquipment(key), /Missing player model 11/);
    ready = true;
    const mesh = await loader.buildStaticModelFromEquipment(key);
    assert.equal(mesh.priority, 10);
    assert.equal(mesh.facePriorities, undefined);
    assert.deepEqual(mesh.skins, [0, 0, 0]);
    assert.deepEqual(mesh.faces, [0, 1, 2, 33697, 0, 1, 2, 33697]);
});

test("decoded loc data isolates mirror state, topology, materials and mutable vertices", async () => {
    const original = ModelData.fromMesh({vertices:[10,-2,20, 128,0,0, 0,0,128],
        faces:[0,1,2,12], materials:{0:[7,0,1,2]}});
    const reads = [];
    const loader = new LocModelLoader({getModel(id) { reads.push(id); return original; }});
    const plain = await loader.getModelData(42, false);
    const reflected = await loader.getModelData(42, true);
    assert.equal(await loader.getModelData(42, true), reflected);
    assert.equal(await loader.getModelData(42, false), plain);
    assert.deepEqual(reads, [42,42]);
    assert.equal(loader.modelDataCache.get(65536 + 42), reflected);
    assert.deepEqual([plain.verticesZ[0], plain.indices1[0], reflected.verticesZ[0], reflected.indices1[0]], [20,0,-20,2]);
    const raw = {models:{4:[42], 10:[42]}};
    const untouched = await loader.getLocModelData(raw,10,0);
    assert.equal(untouched.verticesX, plain.verticesX);
    assert.equal(untouched.faceColors, plain.faceColors);
    assert.notEqual(untouched.faceTextures, plain.faceTextures);
    const data = await loader.getLocModelData({...raw, resize:[256,128,64], offset:[8,1,4],
        recolor:[[12,16]], retexture:[[7,18]]},4,5);
    assert.deepEqual([data.verticesX[0], data.verticesY[0], data.verticesZ[0], data.hdUvOrientation], [-68,-1,-29,768]);
    assert.equal(data.indices1, plain.indices1);
    assert.notEqual(data.verticesX, plain.verticesX);
    assert.deepEqual([data.faceColors[0],data.faceTextures[0]], [16,18]);
    assert.deepEqual([plain.verticesX[0],plain.verticesY[0],plain.verticesZ[0],plain.faceColors[0],plain.faceTextures[0]],
        [10,-2,20,12,7]);
    assert.equal(await loader.getLocModelData(raw,5,0), undefined);
});

test("multipart lookup visits missing parts together, retries misses and welds common vertices before lighting", async () => {
    const reads = [];
    let ready = false;
    const loader = new LocModelLoader({getModel(id) {
        reads.push(id);
        if (!ready && id !== 2) return;
        return ModelData.fromMesh({vertices:[0,0,0,128,0,0,0,-id,128], faces:[0,1,2,id]});
    }});
    const type = {id:55, models:{10:[1,2,3]}, mergeNormals:true};
    assert.equal(await loader.getModel(type,10,0),undefined);
    assert.deepEqual(reads, [1,2,3]);
    assert.equal(loader.entityCache.size,0);
    ready = true;
    const merged = await loader.getModel(type,10,0);
    assert.deepEqual(reads,[1,2,3,1,3]);
    assert.deepEqual([...merged.faceColors],[1,2,3]);
    assert.equal(merged.verticesCount,5);
    assert.equal(merged.normals[0].magnitude,3);
    assert.equal(merged.normals[1].magnitude,3);
    assert.equal(merged.light(64,768,-50,-10,-50).faceColors3.length,3);
});

test("a sparse group is fetched and reread before a loc can be lit", async () => {
    const {CacheIndex} = await import("../web/rs/cache/CacheIndex.js");
    const {GroupMissingError} = await import("../web/rs/cache/js5/GroupMissingError.js");
    const {IndexModelLoader} = await import("../web/rs/model/ModelLoader.js");
    const order = [];
    const data = triangleBytes();
    let ready = false;
    const store = {read(index,id) {
        order.push(["read",index,id]);
        if (!ready) throw new GroupMissingError(index,id,0,100);
        return Int8Array.of(0,0,0,0,data.length,...data);
    }};
    const js5 = {async requestGroup(index,id) {order.push(["fetch",index,id]); ready = true;}};
    const index = new CacheIndex(7,{5:[0]},undefined,undefined,(i,id) => CacheIndex.read(i,id,store,js5));
    const loader = new LocModelLoader(new IndexModelLoader(index));
    const model = await loader.getModel({id:7,models:{10:[5]}},10,0);
    assert.equal(model.faceCount,1);
    assert.deepEqual(order,[["read",7,5],["fetch",7,5],["read",7,5]]);
});

test("multipart failure drains outstanding sparse reads before cleanup", async () => {
    let finish;
    const pending = new Promise(resolve => {finish = resolve;});
    const loader = new LocModelLoader({async getModel(id) {
        if (id === 1) throw new Error("missing archive");
        await pending;
        return ModelData.fromMesh({vertices:[0,0,0,1,0,0,0,0,1],faces:[0,1,2,50]});
    }});
    let rejected = false;
    const attempt = assert.rejects(loader.getModel({id:3,models:{10:[1,2]}},10,0), /missing archive/)
        .then(() => {rejected = true;});
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(rejected,false);
    finish();
    await attempt;
    assert.equal(loader.modelDataCache.size,1);
    loader.clearCache();
    assert.equal(loader.modelDataCache.size,0);
});
