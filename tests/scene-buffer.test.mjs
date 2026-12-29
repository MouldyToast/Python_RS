import assert from "node:assert/strict";
import test from "node:test";
import { finishBuild } from "../web/common/utils/BuildSteps.js";
import { Int32IndexMap } from "../web/common/utils/Int32IndexMap.js";
import { IndexBuffer } from "../web/render/buffer/IndexBuffer.js";
import { getModelHash, getModelSignature, ModelHashBuffer } from "../web/render/buffer/ModelHashBuffer.js";
import { SceneBuffer, ModelFaceScratch, countModelFaces, getModelFacesFiltered } from "../web/render/buffer/SceneBuffer.js";
import { VertexBuffer } from "../web/render/buffer/VertexBuffer.js";
import { buildGroundItemGeometry } from "../web/render/ground/GroundItemMeshBuilder.js";
import { compactFarGeometry } from "../web/render/loader/FarMapData.js";
import { addSceneModels, buildLocGeometryData } from "../web/render/loader/SdMapDataLoader.js";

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
    const {vertices, indices} = packed.buildLocAnimationData({frames: [[72,3,1]], framesAlpha: [[0,18,1]]});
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
        buffer.roofCutawayGeometry = true;
        finishBuild(addSceneModels(new ModelHashBuffer(), buffer, models, minimize, () => [0,1]));
        return buffer;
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
    assert.ok(result.sceneryCommands.every(c => c.instances.every(i => !("model" in i))));
    for (const other of [build(999,copies), build(1000,copies,true), build(3000,[[0],[1]])]) {
        assert.ok(other.opaque.full.every(r => !r.native.contoured));
    }
});

test("shared draws keep opaque order and sort alpha stably across textures and face transparency", () => {
    const m = model(8);
    m.faceRenderPriorities = Int8Array.of(5, 4, 5, 4, 4, 5, 0, 1);
    m.faceAlphas.set([0, 0, 64, 0, 64, 0, 64, 0]);
    m.faceTextures[3] = m.faceTextures[5] = 8;
    m.faceColors3[6] = -2;
    m.faceBias = Int8Array.of(1, 2, 3, -4, 5, 6, 7, 8);
    const buffer = new SceneBuffer(new Set([8]), new Map([[8, 0]]));
    function write(transparent) {
        const start = buffer.indices.length;
        buffer.addSharedModel({model: m}, transparent);
        return Array.from(buffer.indices.view(start), i => buffer.vertexBuf.faceBias[i]);
    }
    const corners = faces => faces.flatMap(v => [v, v, v]);
    assert.deepEqual(write(false), corners([1, 2, 8]));
    assert.deepEqual(write(true), corners([-4, 5, 3, 6]));
    assert.deepEqual(write(false), corners([1, 2, 8]));
});

test("retained signatures prefix each lit array and preserve the exact Float32 UV tail", () => {
    const m = model(1), scratch = new ModelHashBuffer(0);
    m.uvs = new Float32Array(8).subarray(1, 7);
    const sign = () => getModelSignature(scratch, m);
    const original = sign();
    m.faceColors[0]++;
    assert.equal(sign(), original, "base colours participate in grouping, not the SD fragment signature");
    for (const name of ["faceColors1", "faceColors2", "faceColors3", "verticesX", "verticesY", "verticesZ",
        "contourVerticesY", "indices1", "indices2", "indices3", "faceAlphas", "faceRenderPriorities",
        "faceRenderLayers", "faceDecalRanks", "faceTextures"]) {
        const data = m[name];
        m[name] = data ? [data[0] + 1, ...data.slice(1)] : [];
        assert.notEqual(sign(), original, name);
        m[name] = data;
    }
    m.verticesX = [1, 2];
    m.verticesY = [3];
    const split = sign();
    m.verticesX = [1];
    m.verticesY = [2, 3];
    assert.notEqual(sign(), split);
    const zero = sign();
    for (const value of [-0, 0.000001, 0.125]) {
        m.uvs[5] = value;
        assert.notEqual(sign(), zero);
    }
});

test("chunks after animation rebase indices, shared commands and segment offsets exactly once", () => {
    const writer = new SceneBuffer(new Set(), new Map());
    writer.addModelAnimFrame(model(1), false);
    function* triangle() {
        const offset = writer.indexByteOffset();
        writer.addModelAnimFrame(model(1), false);
        writer.addCommand({chunk:[0,0], level:0, priority:1}, false, offset, 3,
            {min:[0,0,0], max:[1,1,1]}, undefined, undefined, [{offset, elements:3}]);
        writer.opaque.lod.push(writer.opaque.full[0]);
    }
    const chunks = [0,1].map(() => finishBuild(writer.buildChunk(triangle(), [])));
    const [a,b] = writer.chunkFragments(chunks);
    assert.deepEqual([a.indexBase,b.indexBase], [3,6]);
    assert.equal(a.vertices.buffer, b.vertices.buffer);
    assert.equal(a.indices.buffer, b.indices.buffer);
    assert.equal(a.vertices.buffer.byteLength, 6 * 12);
    assert.equal(a.indices.buffer.byteLength, 6 * 4);
    const upload = buildLocGeometryData(writer);
    structuredClone(upload, {transfer:[upload.nativeScenery.vertices.buffer, upload.nativeScenery.indices.buffer]});
    const destination = new SceneBuffer(new Set(), new Map());
    destination.addModelAnimFrame(model(1), false);
    for (const f of [b,a,b]) destination.appendFragment(f, []);
    assert.deepEqual(destination.indices.toArray(), Array.from({length:12}, (_,i) => i));
    for (const [i, {native}] of destination.opaque.full.entries()) {
        assert.equal(native, destination.opaque.lod[i].native);
        assert.equal(native.drawId, i);
        assert.equal(native.offset, 12 * (i + 1));
        assert.equal(native.segments[0].offset, native.offset);
    }
    assert.equal(b.commands.opaque.full[0].native.offset, 0);
    assert.equal(b.commands.opaque.full[0].native.drawId, 0);
});

test("closing or failing mid-chunk restores parent lists, typed cursors and vertex lookup", () => {
    const writer = new SceneBuffer(new Set(), new Map());
    writer.addModelAnimFrame(model(1), false);
    const outer = writer.commandLists(), lookup = writer.vertexBuf.vertexIndices;
    function* interrupted() {
        assert.notEqual(writer.vertexBuf.vertexIndices, lookup);
        writer.addModelAnimFrame(model(1), false);
        writer.opaque.full.push({});
        yield;
        throw new Error("interrupted");
    }
    for (const close of [true,false]) {
        const gen = writer.buildChunk(interrupted(), []);
        gen.next();
        if (close) gen.return();
        else assert.throws(() => gen.next(), /interrupted/);
        for (const [key,value] of Object.entries(outer)) assert.equal(writer[key], value);
        assert.equal(writer.vertexBuf.vertexIndices, lookup);
        assert.equal(writer.indices.length, 3);
        assert.equal(writer.vertexBuf.count, 3);
    }
    writer.addModelAnimFrame(model(1), false);
    assert.deepEqual(writer.indices.toArray(), [0,1,2,0,1,2]);
});

test("ground items and static and animated instance sources keep TSPS face bands on both passes", () => {
    const mesh = model(4);
    mesh.faceRenderPriorities = Int8Array.of(4, 5, 8, 9);
    mesh.faceAlphas.set([0, 0, 128, 128]);
    const buf = new SceneBuffer();
    const opaque = [], alpha = [];
    const bands = vertices => Array.from({length: vertices.length / 27}, (_, i) =>
        Math.floor(vertices[i * 27 + 8] * 8) & 7);
    buf.addModelVertices(mesh, 0, 0, 0, opaque, alpha, new Set());
    assert.deepEqual(bands(opaque), [4, 5]);
    assert.deepEqual(bands(alpha), [6, 7]);
    const frames = [buf.addModelAnimFrame(mesh, false)], framesAlpha = [buf.addModelAnimFrame(mesh, true)];
    const anim = buf.packLocFrames({indices: buf.indices.view(), models: buf.models}, {frames, framesAlpha});
    assert.deepEqual(bands(anim.vertices), [4, 5, 6, 7]);
    delete mesh.faceRenderPriorities;
    mesh.priority = 6;
    opaque.length = 0;
    buf.addModelVertices(mesh, 0, 0, 0, opaque, [], new Set());
    assert.deepEqual(bands(opaque), [0, 0], "a single model priority is not a face band");
});

test("biased corners stay distinct through vertex reuse, capacity growth and far remapping", () => {
    const vertices = new VertexBuffer(1);
    const add = bias => vertices.addVertex(10, 20, 30, 42, 128, 0.5, 1, 600, true, 7, true, bias);
    assert.equal(add(0), 0);
    assert.equal(vertices.faceBias, undefined);
    assert.equal(add(12), 1);
    assert.equal(add(-2), 2);
    assert.equal(add(12), 1);
    for (let i = 0; i < 250; i++) vertices.addVertex(i, 0, 0, 80, 255, 0, 0, -1);
    assert.equal(add(-2), 2);
    assert.deepEqual(vertices.words.slice(0, 3), vertices.words.slice(3, 6));
    const far = compactFarGeometry(vertices.words, Uint32Array.of(2, 1, 2, 0, 1, 2),
        [[{offset: 0, elements: 6}]], vertices.faceBias);
    assert.deepEqual([...far.faceBias], [-2, 12, 0]);
    assert.deepEqual([...far.indices], [0, 1, 0, 2, 1, 0]);
});

test("bias belongs to the face, independently of material, priority, pass, animation and instance packing", () => {
    const m = model(4), hash = new ModelHashBuffer();
    m.faceRenderPriorities = Int8Array.of(4, 4, 5, 4);
    m.faceAlphas.set([0, 0, 128, 128]);
    m.faceTextures.fill(8);
    const key = getModelHash(hash, m), signature = getModelSignature(hash, m);
    m.faceBias = Int8Array.of(0, 2, 12, -1);
    assert.notEqual(getModelHash(hash, m), key);
    assert.notEqual(getModelSignature(hash, m), signature);
    const writer = new SceneBuffer(new Set(), new Map([[8, 600]]));
    const deferred = new SceneBuffer();
    const biases = {opaque: [], alpha: []}, vertices = [], alpha = [];
    deferred.addModelVertices(m, 4096, -192, 4096, vertices, alpha, new Set(), true, biases);
    const expected = [0, 2, -1, 12].flatMap(v => Array(6).fill(v));
    assert.deepEqual(biases.opaque.concat(biases.alpha), expected);
    const ground = buildGroundItemGeometry(m, new Set());
    assert.deepEqual([...ground.faceBias], [0, 2, -1, 12].flatMap(v => Array(3).fill(v)));
    const anim = buf => ({frames: [buf.addModelAnimFrame(m, false, undefined, true)],
        framesAlpha: [buf.addModelAnimFrame(m, true, undefined, true)]});
    const frames = anim(deferred);
    const unpacked = deferred.packLocFrames({models: deferred.models, indices: deferred.indices.view()}, frames);
    assert.deepEqual([...unpacked.faceBias], expected);
    const geometry = writer.buildLocAnimationData(anim(writer));
    assert.deepEqual(Array.from(geometry.indices, i => geometry.faceBias[i]), expected);
    const instance = new SceneBuffer(new Set(), new Map([[8, 600]]));
    const sm = {prepacked: true, vertices, alpha, textureIds: true, faceBias: biases.opaque,
        alphaBias: biases.alpha, opaqueStart: 0, alphaStart: 0, chunk: [0, 0]};
    for (const transparent of [false, true]) instance.addModelGroup({models: [sm], transparent});
    const native = buildLocGeometryData(instance).nativeScenery;
    assert.deepEqual(Array.from(native.indices, i => native.faceBias[i]), expected);
});
