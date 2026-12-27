import assert from "node:assert/strict";
import test from "node:test";
import { finishBuild } from "../web/common/utils/BuildSteps.js";
import { Int32IndexMap } from "../web/common/utils/Int32IndexMap.js";
import { IndexBuffer } from "../web/render/buffer/IndexBuffer.js";
import { getModelHash, ModelHashBuffer } from "../web/render/buffer/ModelHashBuffer.js";
import { SceneBuffer, ModelFaceScratch, countModelFaces, getModelFacesFiltered } from "../web/render/buffer/SceneBuffer.js";
import { VertexBuffer } from "../web/render/buffer/VertexBuffer.js";
import { addSceneModels } from "../web/render/loader/SdMapDataLoader.js";

test("index views support overlapping LOD reads, exact capacity, growth, truncation and transfer", () => {
    const indices = new IndexBuffer(0);
    assert.ok(indices.view() instanceof Int32Array);
    assert.equal(indices.length, 0);
    for (let i = 0; i < 13; i++) indices.push(i);
    const backing = indices.view().buffer;
    indices.push3(65535, 65536, 65537);
    assert.equal(indices.view().buffer, backing);
    const old = indices.view(13);
    indices.appendRebased(old, 1);
    assert.notEqual(indices.view().buffer, backing);
    assert.deepEqual([...indices.view(16)], [65536, 65537, 65538]);
    const expected = indices.toArray();
    for (let i = 0; i < 10; i++) {
        indices.appendRebased(indices.view(), 0);
        expected.push(...expected);
    }
    assert.deepEqual(indices.toArray(), expected);
    indices.length = 16;
    indices.push3(indices.get(15), indices.get(14), indices.get(13));
    assert.deepEqual([...indices.view(16, 200)], [65537, 65536, 65535]);
    for (const length of [20, -1, 1.5, NaN]) assert.throws(() => { indices.length = length; }, RangeError);
    const copy = indices.slice(13, 16);
    structuredClone(copy, {transfer: [copy.buffer]});
    assert.equal(indices.get(14), 65536);
    indices.length = 0;
    indices.push(0xffffffff);
    assert.equal(indices.get(0), -1);
    assert.equal(new Uint32Array(indices.slice().buffer)[0], 0xffffffff);
});

test("SD hash collisions compare all words across growth and a fresh chunk lookup", () => {
    const a = [8959,7282,6144,23960,255,0,0,-1], b = [3324,6632,12623,48327,255,0,0,-1];
    const buffer = new VertexBuffer(0);
    assert.equal(buffer.addVertex(...a), 0);
    assert.equal(buffer.addVertex(...b), 1);
    assert.equal(buffer.vertexIndices.get(1764043329), 0);
    assert.equal(buffer.vertexIndices.get(1764043330), 1);
    for (let i = 0; i < 65536; i++) buffer.addVertex(0,0,0,i,255,0,0,-1);
    assert.equal(buffer.addVertex(0,0,0,65535,255,0,0,-1), 65537);
    assert.equal(buffer.addVertex(...a), 0);
    assert.equal(buffer.addVertex(...b), 1);
    assert.equal(buffer.addVertex(...a, false), 65538);
    buffer.vertexIndices = new Int32IndexMap();
    assert.equal(buffer.addVertex(...a), 65539);
    assert.equal(buffer.addVertex(...a), 65539);
    assert.deepEqual(buffer.words.slice(0, 3), buffer.words.slice(65539 * 3, 65540 * 3));
});

function model(count = 5) {
    return {
        verticesCount: 3, verticesX: [0,128,0], verticesY: [0,0,-64], verticesZ: [0,0,128],
        faceCount: count, indices1: new Int32Array(count), indices2: new Int32Array(count).fill(1),
        indices3: new Int32Array(count).fill(2), faceColors: new Uint16Array(count).fill(51),
        faceColors1: new Int32Array(count).fill(62), faceColors2: new Int32Array(count).fill(63),
        faceColors3: new Int32Array(count).fill(64), faceAlphas: new Int8Array(count),
        faceTextures: new Int16Array(count).fill(-1), uvs: new Float32Array(6 * count),
    };
}

test("model grouping uses shaded and base colours, transparency, local positions and optional authored UV bits", () => {
    const m = model(), h = new ModelHashBuffer(0);
    const hash = getModelHash(h, m);
    for (const field of ["faceColors1","faceColors2","faceColors3","faceColors","faceAlphas",
        "verticesX","verticesY","verticesZ","faceTextures"]) {
        m[field][0]++;
        assert.notEqual(getModelHash(h, m), hash, field);
        m[field][0]--;
    }
    m.textureCoords = Int8Array.of(0);
    m.hdUvOrientation = 0;
    m.uvs = new Float32Array(32).subarray(1,31);
    const authored = getModelHash(h, m, true);
    for (const field of ["indices1", "indices2", "indices3", "textureCoords", "uvs"]) {
        const delta = field === "uvs" ? 0.125 : 1;
        m[field][0] += delta;
        assert.equal(getModelHash(h, m), hash);
        assert.notEqual(getModelHash(h, m, true), authored, field);
        m[field][0] -= delta;
    }
    m.hdUvOrientation++;
    assert.notEqual(getModelHash(h, m, true), authored);
});

test("hidden, flat and translucent faces use scratch only until the next filter or frame", () => {
    const m = model(), textures = new Set([8]);
    m.faceColors3.set([-2,-1,64,64,64]);
    m.faceTextures[2] = 8;
    m.uvs.set([0.5,1,1,0,0,1], 12);
    m.faceAlphas.set([0,1,0,-1,-128]);
    m.faceRenderPriorities = Int8Array.of(0,4,5,1,1);
    const scratch = new ModelFaceScratch();
    assert.deepEqual([...countModelFaces(m, textures)], [1,3]);
    const faces = getModelFacesFiltered(m, textures, true, scratch);
    assert.deepEqual(faces.map(f => [f.index,f.alpha]), [[3,3],[4,128],[2,255]]);
    assert.equal(faces, getModelFacesFiltered(m, textures, false, scratch));
    assert.deepEqual(faces.map(f => f.index), [1]);
    const deferred = new SceneBuffer(textures);
    const alpha = deferred.addModelAnimFrame(m, true, undefined, true);
    const opaque = deferred.addModelAnimFrame(m, false);
    assert.deepEqual(deferred.models.map(s => s.faces), [[3,4,2],[1]]);
    const frames = deferred.packLocFrames({indices: deferred.indices.view(), models: deferred.models},
        {frames: [opaque], framesAlpha: [alpha]});
    assert.deepEqual(frames.frames, [[[0,3],[3,18]]]);
    const packed = new SceneBuffer(textures, new Map([[8, 600]]));
    assert.deepEqual(packed.addModelAnimFrame(m, true, undefined, true), [0,18,1]);
    assert.deepEqual(packed.addModelAnimFrame(m, false), [72,3,1]);
    const {vertices, indices} = SceneBuffer.toFragment(packed);
    assert.deepEqual([...indices.slice(0,6)], [0,1,2,2,1,0]);
    const word = (i, k) => vertices[indices[i] * 3 + k];
    assert.deepEqual([0,6,12,18].map(i => word(i,2) >>> 9 & 255), [3,128,255,255]);
    assert.deepEqual([18,19,20].map(i => word(i,1) >>> 15), [62,62,62]);
    assert.notEqual(word(12,2) >>> 6 & 7, word(18,2) >>> 6 & 7);
    assert.equal((word(12,1) >>> 22 & 511) | ((word(12,2) & 32) << 4), 600);
    assert.equal(16 - (word(12,0) & 2047) / 64, 1);
    assert.throws(() => packed.addModelAnimFrame({...m, uvs: undefined}, true), /texture coordinates/);
    assert.deepEqual(packed.addModelAnimFrame(m, false), [84,3,1]);
});

test("each pass applies 3000 independently, shares upper roof meshes and merges forced or single copies", () => {
    const build = (count, placements, minimize = false) => {
        const m = model(count + 2);
        m.faceAlphas.set([-64,-128]);
        m.faceRenderPriorities = new Int8Array(m.faceCount);
        m.faceRenderPriorities[0] = 5;
        const buffer = new SceneBuffer(new Set(), new Map(), undefined, true);
        const models = placements.map(([level, forceMerge], i) => ({model: m, sceneX: 64 + i * 128, sceneZ: 64,
            sceneHeight: 0, priority: 1, level, planeCullLevel: level, interactId: 23, contourGround: 0,
            chunk: [0,0], forceMerge, roofTile: level ? [i,0] : undefined}));
        finishBuild(addSceneModels(new ModelHashBuffer(), buffer, models, minimize, () => [0,1], true));
        return SceneBuffer.toFragment(buffer);
    };
    const copies = [[1],[1],[0],[0,true]];
    const result = build(1000, copies);
    const [one,two,ground] = result.opaque.full;
    assert.equal(one.native.offset, two.native.offset);
    assert.deepEqual([one.roofTile,two.roofTile], [[0,0],[1,0]]);
    assert.equal(one.native.contoured, true);
    assert.equal(ground.native.elements, 6000);
    assert.equal(ground.native.contoured, false);
    assert.ok(result.alpha.full.every(r => !r.native.contoured));
    assert.ok(result.commands.every(c => c.instances.every(i => !("model" in i))));
    for (const other of [build(999,copies), build(1000,copies,true), build(3000,[[0],[1]])]) {
        assert.ok(other.opaque.full.every(r => !r.native.contoured));
    }
});
