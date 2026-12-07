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

function triangle(transparency = 0) {
    const footer = [0, 3, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0, 1, 0, 3, 0, 0, 0, 0, 255, 253];
    return ModelData.decode(Int8Array.of(0, 1, 4, 1, transparency, 64, 65, 65, 0x15, 0x18, 65, 65, ...footer));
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
    const layers = await loader.buildStaticModel([0, 1, 2, 3, 4, 5, 6]);
    assert.deepEqual(layers.map(mesh => mesh.renderLayer), [7, 7, undefined, undefined, 7, 7, 0, 0]);
    assert.deepEqual(Array.from(layers[2].faceRenderLayers), [0]);
    assert.deepEqual(Array.from(layers[3].faceRenderLayers), [3]);
});

test("worn models use kit coverage, ordered recolors, transforms and cape priorities", async () => {
    const loaded = [];
    const objects = new Map([
        [100, {wearPos: 4, wearPos2: 6, maleModel: 100, resizeX: 64, resizeY: 128, resizeZ: 128,
            manwearXOff: -1, manwearYOff: 2, manwearZOff: 3, recolorFrom: [5400, 61], recolorTo: [61, 33]}],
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
    assert.deepEqual(Array.from(mesh.faceRenderLayers).slice(-3), [7, 0, 5]);
    assert.equal(mesh.faces.at(-5), 33);
    const bodyVertex = mesh.faces.at(-8) * 3;
    assert.deepEqual(mesh.vertices.slice(bodyVertex, bodyVertex + 3), [-3, 2, 3]);
});
