import assert from "node:assert/strict";
import test from "node:test";

import { finishBuild } from "../web/common/utils/BuildSteps.js";
import { sceneryRangeVisible, useLodRange } from "../web/render/SceneryVisibility.js";
import { SceneBuffer, createModelInfoTextureData } from "../web/render/buffer/SceneBuffer.js";
import { makeGeometry, SdMapDataLoader, getSceneChunkCache } from "../web/render/loader/SdMapDataLoader.js";
import { SceneChunkCache } from "../web/render/loader/SceneChunkCache.js";

const lumbridge = (50 << 8) | 50;
const type = {width: 1, length: 1, resize: [128, 128, 128], offset: [0, 0, 0], recolor: {}, retexture: {}};
const model = {vertices: [0, 0, 0, 128, 0, 0, 0, -128, 128], faces: [0, 1, 2, 5400],
    materials: {0: [3, 0, 1, 2]}};

function buildInput(positions = [[1, 1, 1], [2, 2, 1], [2, 9, 1], [1, 17, 1]]) {
    const planes = Array.from({length: 4}, () => ({heights: new Int16Array(4096), locations: []}));
    planes[0].locations = positions.map(([id, x, z]) => [id, x, z, 10, 0, [id]]);
    const scene = {square: [50, 50], planes,
        types: {1: type, 2: {...type, seqId: 478}},
        models: {1: model, 2: {...model, faceOpacities: {0: 128}}}};
    return {scene, level: 0, layers: new Map([[3, 1]]), heights: new Map(), locUpdate: "loc"};
}

function assertGeometry(input, actual) {
    const expected = makeGeometry(input.scene, 0, input.layers,
        (x, z, level) => input.scene.planes[level].heights[Math.min(63, x) * 64 + Math.min(63, z)] / 128,
        null, undefined, {includeTerrain: false, locGroup: "loc"});
    assert.equal(actual.geometry, undefined);
    assert.deepEqual(actual.animatedLocations, expected.animatedLocations);
    assert.deepEqual(actual.bounds, expected.bounds);
    assert.equal(actual.opaqueEnd, expected.opaqueEnd);
    function words(mesh) {
        const {vertices, indices} = mesh.nativeScenery;
        const result = [];
        for (const tier of [mesh.sceneryDrawRanges, mesh.sceneryDrawRangesAlpha]) {
            for (const {native: {offset, elements}} of [...tier.full, ...tier.ungrouped]) {
                for (const id of indices.subarray(offset / 4, offset / 4 + elements)) {
                    result.push(...vertices.subarray(id * 3, id * 3 + 3));
                }
            }
        }
        return result;
    }
    assert.deepEqual(words(actual), words(expected));
}

function transfer(mesh) {
    const {vertices, indices} = mesh.nativeScenery;
    structuredClone(mesh, {transfer: [vertices.buffer, indices.buffer]});
}

test("ordinary loc-only builds keep unchanged chunks and rebase alpha and animation ranges", t => {
    const loader = new SdMapDataLoader();
    const pack = t.mock.method(SceneBuffer.prototype, "buildChunk");
    const initial = buildInput();
    const cold = loader.buildGeometry(initial);
    assert.equal(pack.mock.callCount(), 3);
    const copy = structuredClone(cold);
    transfer(cold);
    const warm = loader.buildGeometry(initial);
    assert.equal(pack.mock.callCount(), 3, "an unchanged square packs zero chunks");
    assert.deepEqual(warm, copy);

    const changed = buildInput([[2, 2, 1], [2, 9, 1], [1, 17, 1]]);
    const rebuilt = loader.buildGeometry(changed);
    assert.equal(pack.mock.callCount(), 4, "felling one tree packs only its 8×8 chunk");
    assert.equal(rebuilt.animatedLocations[1].index, 1, "a reused fragment refers to its current placement index");

    const movedTexture = {...changed, layers: new Map([[3, 2]])};
    const moved = loader.buildGeometry(movedTexture);
    assert.equal(pack.mock.callCount(), 7, "a changed texture slot invalidates each chunk");
    assertGeometry(initial, warm);
    assertGeometry(changed, rebuilt);
    assertGeometry(movedTexture, moved);
});

test("cutout textures keep their own opaque and alpha tier bounds across cached loc builds", () => {
    const loader = new SdMapDataLoader();
    const input = buildInput([[1, 1, 1], [2, 1, 0]]);
    input.scene.types[2] = {...type, retexture: {3: 8}};
    input.scene.models[2] = model;
    input.layers.set(8, 2);
    const transparent = new Set([8]);
    const map = {x: 3200, z: 3200};
    const point = {x: 3201.5, y: 3175.5};
    const drawTier = ({sceneryDrawRanges, sceneryDrawRangesAlpha}) => {
        const opaque = sceneryDrawRanges.lod;
        const alpha = sceneryDrawRangesAlpha.lod;
        assert.equal(opaque.length, 1);
        assert.equal(alpha.length, 1);
        assert.equal(useLodRange(opaque[0], map, point, 23), true);
        assert.equal(useLodRange(alpha[0], map, point, 23), true);
        assert.equal(sceneryRangeVisible(opaque[0], map, point, 25, () => true), false);
        assert.equal(sceneryRangeVisible(alpha[0], map, point, 25, () => true), true);
    };
    drawTier(loader.buildGeometry(input, undefined, transparent));
    drawTier(loader.buildGeometry(input, undefined, transparent));
    const opaqueOnly = loader.buildGeometry(input, undefined, new Set());
    assert.equal(opaqueOnly.sceneryDrawRangesAlpha.lod.length, 0);
    assert.equal(sceneryRangeVisible(opaqueOnly.sceneryDrawRanges.lod[0], map, point, 25, () => true), true);
});

test("model changes invalidate one chunk and instance builds leave the cache untouched", t => {
    const loader = new SdMapDataLoader();
    const pack = t.mock.method(SceneBuffer.prototype, "buildChunk");
    const input = buildInput([[1, 1, 1], [2, 9, 1], [2, 17, 1]]);
    loader.buildGeometry(input);
    input.scene.models[1] = {...model, faces: [0, 1, 2, 7112]};
    const relit = loader.buildGeometry(input);
    assert.equal(pack.mock.callCount(), 3, "TSPS SD textured shading ignores a base-only colour change");
    assertGeometry(input, relit);
    input.scene.models[1] = {...input.scene.models[1], materials: {}};
    const changed = loader.buildGeometry(input);
    assert.equal(pack.mock.callCount(), 4);
    const instance = loader.buildGeometry({...input, instance: true});
    assert.equal(pack.mock.callCount(), 4, "instances bypass retained chunks");
    const restored = loader.buildGeometry(input);
    assert.equal(pack.mock.callCount(), 4);
    assertGeometry(input, changed);
    assertGeometry(input, instance);
    assert.deepEqual(restored, changed);
});

test("chunk cache keeps the latest squares within its square and byte limits", () => {
    const cache = new SceneChunkCache(2, 70);
    const chunks = length => new Map([[0, {signature: new Float64Array(1),
        fragment: {vertices: new Uint8Array(length), indices: new Int32Array()}}]]);
    cache.store(1, chunks(22));
    cache.store(2, chunks(22));
    cache.store(1, chunks(22));
    cache.store(3, chunks(22));
    assert.equal(cache.chunksOf(2), undefined);
    assert.ok(cache.chunksOf(1));
    cache.store(3, chunks(65));
    assert.equal(cache.chunksOf(3), undefined);
    assert.ok(cache.chunksOf(1));
    cache.clear();
    assert.equal(cache.chunksOf(1), undefined);
});

test("normal merging across a chunk edge invalidates the affected neighbor fragment", t => {
    const loader = new SdMapDataLoader();
    const pack = t.mock.method(SceneBuffer.prototype, "buildChunk");
    const input = buildInput([[1, 7, 1], [2, 8, 1], [3, 17, 1]]);
    input.scene.types = {1: {...type, mergeNormals: true}, 2: {...type, mergeNormals: true}, 3: type};
    input.scene.models = {
        1: {vertices: [64, 0, -64, 64, 0, 64, 64, -64, 0], faces: [0, 1, 2, 80], materials: {}},
        2: {vertices: [-64, 0, -64, -64, 0, 64, -64, -64, 0], faces: [0, 1, 2, 80], materials: {}},
        3: model,
    };
    const initial = loader.buildGeometry(input);
    assert.equal(initial.opaqueEnd, 27, "the shared internal faces are hidden");
    input.scene.planes[0].locations.splice(1, 1);
    const updated = loader.buildGeometry(input);
    assert.equal(updated.opaqueEnd, 54);
    assert.equal(pack.mock.callCount(), 4, "the surviving face repacks, the distant chunk is reused");
    assertGeometry(input, updated);
});

test("scenery filters by placement bounds and never redraws a resident animation's rest mesh", async () => {
    const {filterSceneryRanges} = await import("../web/render/render/draw2.js");
    const {sceneryRangeVisible} = await import("../web/render/SceneryVisibility.js");
    const loader = new SdMapDataLoader();
    const input = buildInput([[2,1,1], [2,2,1], [2,3,1], [2,4,1], [2,40,1]]);
    input.scene.models[2] = model;
    const mesh = loader.buildGeometry(input);
    const map = {x: 3200, z: 3200}, point = {x: 3201, y: 3201};
    const visible = range => sceneryRangeVisible(range, map, point, 25, () => true);
    const culling = {map, point, lodDistance: 23};
    assert.equal(mesh.sceneryDrawRanges.ungrouped.length, 5);
    assert.equal(visible({}), true);
    mesh.animatedOpaqueStarts = new Set([54]);
    assert.deepEqual(filterSceneryRanges(mesh, visible, undefined, culling).map(c => c.offset), [0,12,36]);
    assert.deepEqual(filterSceneryRanges(mesh, () => false, undefined, culling), []);
});

test("the native scenery command submits both props when its bounds cross the cutoff", async () => {
    const {filterSceneryRanges, addLocAlphaDraws} = await import("../web/render/render/draw2.js");
    const {sceneryRangeVisible} = await import("../web/render/SceneryVisibility.js");
    const input = buildInput([[1,24,1], [1,26,1], [1,32,1]]);
    // One opaque and one alpha face in each placement.
    input.scene.models[1] = {...model, faces: [...model.faces, ...model.faces], faceOpacities: {1:128}};
    const loader = new SdMapDataLoader();
    const map = {x:3200,z:3200};
    for (const mesh of [loader.buildGeometry(input), loader.buildGeometry(input)]) {
        assert.deepEqual(mesh.sceneryDrawRanges.full.map(range => range.native.instanceCount * range.native.elements / 3), [2,1]);
        assert.deepEqual(mesh.sceneryDrawRangesAlpha.lod.map(range => range.native.instanceCount * range.native.elements / 3), [2,1]);
        assert.equal(mesh.sceneryDrawRanges.full[0].bounds.min[0] + 32, 24.45);
        mesh.opaqueRanges = [[0, mesh.opaqueEnd]];
        for (const x of [3201, 3200]) {
            // The same chunk is full at x=3201 and distant at x=3200.
            const point = {x,y:3201};
            const culling = {map, point, lodDistance:23};
            const visible = range => sceneryRangeVisible(range, map, point, 25, () => true);
            assert.equal(visible({bounds: {min:[-5.5,0,-31], max:[-4.5,1,-30]}}), false);
            assert.deepEqual(filterSceneryRanges(mesh, visible, undefined, culling).map(c => c.elements), [6]);
            const draws = [];
            addLocAlphaDraws(mesh, Array(16).fill(0), 0, 0, draws, visible, () => 0, culling, () => {});
            assert.deepEqual(draws.map(d => d.nativeCommand.elements), [6]);
        }
    }
});

test("large repeated models keep their own full command unless draws are minimized", () => {
    const input = buildInput([[1,24,1], [1,26,1], [2,27,1]]);
    input.scene.types[1] = {...type, contourGround:true};
    input.scene.types[2] = type;
    input.scene.models[1] = {...model, faces: Array.from({length:1500}, () => model.faces).flat()};
    input.scene.models[2] = {...model, vertices: model.vertices.map(v => v / 2)};
    input.scene.planes[0].heights[5 * 64 + 5] = 512;
    input.scene.planes[0].heights[27 * 64 + 2] = 128;
    const loader = new SdMapDataLoader();
    const {sceneryDrawRanges, nativeScenery} = loader.buildGeometry(input);
    assert.deepEqual(sceneryDrawRanges.full.map(range => range.native.instanceCount * range.native.elements / 3), [3000,1]);
    const command = sceneryDrawRanges.full[0].native;
    assert.equal(command.instanceCount, 2);
    assert.equal(command.contoured, true);
    assert.equal(command.elements, 4500, "only one repeated mesh is indexed");
    assert.equal(new Set(nativeScenery.indices.subarray(command.offset / 4, command.offset / 4 + command.elements)).size, 6,
        "the textured and untextured copies of each corner are each stored once");
    const texels = nativeScenery.modelTextureData;
    assert.equal(texels[0], 3, "draw header points to the first instance texel");
    assert.deepEqual(Array.from(texels.slice(12, 20)), [3136, 16576, 17, 1, 3392, 16576, 17, 1]);
    assert.equal(sceneryDrawRanges.full[0].bounds.max[1], 3.55);
    assert.deepEqual(sceneryDrawRanges.lod.map(range => range.native.instanceCount * range.native.elements / 3), [3001]);
    const minimized = loader.buildGeometry({...input, minimizeDrawCalls:true});
    assert.deepEqual(minimized.sceneryDrawRanges.full.map(range => range.native.instanceCount * range.native.elements / 3), [3001]);
});

test("the model-info texture preserves rounded instance height offsets", () => {
    const model = {level: 0, planeCullLevel: 0, priority: 1, interactId: 1, sceneZ: 256};
    const modelTextureData = createModelInfoTextureData([{instances: [
        {...model, heightOffset: 0, sceneX: 128}, {...model, heightOffset: 15, sceneX: 256},
    ]}]);
    const [x, z, bits] = modelTextureData.subarray(8, 11);
    assert.deepEqual([x, z & 0x3fff, (bits >> 8) * 8], [256, 256, 16]);
});

test("packed vertices retain material bits and reuse indices when the buffer grows", async () => {
    const {VertexBuffer} = await import("../web/render/buffer/VertexBuffer.js");
    const packed = new VertexBuffer(1);
    const corner = [96,-64,160,70,193,1.5,-0.5,600,true,5,true];
    assert.equal(packed.addVertex(...corner), 0);
    assert.equal(packed.addVertex(0,0,0,5400,255,0,0,-1), 1);
    assert.equal(packed.addVertex(...corner), 0);
    const [a,b,c] = packed.words;
    assert.deepEqual([(a >>> 17) - 16384, (b & 32767) - 16384, (c >>> 17) - 16384], [96,64,160]);
    const hsl = (b >>> 15) & 65535;
    assert.equal((hsl >>> 7) | (((c >>> 5) & 1) << 9), 600);
    assert.equal(hsl & 127, 70);
    assert.equal((c >>> 9) & 255, 193);
    assert.equal((c >>> 6) & 7, 5);
    assert.equal(16 - ((((a >>> 11) & 63) | ((c & 31) << 6)) / 64), 1.5);
    assert.equal(16 - (a & 2047) / 64, -0.5);
});

test("pre-packed instance scenery and doors use indexed full and distant commands", () => {
    const input = buildInput([]);
    input.locUpdate = undefined;
    input.instance = true;
    input.scrollingLayers = new Set();
    for (const plane of input.scene.planes) Object.assign(plane, {colors: Array(4096).fill(null), floorTextures: {}, overlays: {}});
    const sceneModel = {prepacked: true, modelKey: 1187, level: 0, planeCullLevel: 0,
        priority: 1, lowDetail: false, chunk: [24, 0]};
    const vertex = [-7,0,-31,-5401,0,0,0,0,-1];
    const vertices = Float32Array.from([...vertex, ...vertex, ...vertex]);
    input.scene.planes[0].staticLocs = [
        {id:1187, vertices, sceneModel},
        {id:1188, vertices, alpha:vertices, door:true, sceneModel},
    ];
    const result = new SdMapDataLoader().buildGeometry(input);
    assert.deepEqual([...result.nativeScenery.indices], [0,0,0,1,1,1]);
    assert.deepEqual(result.nativeScenery.vertices.slice(0,3), result.nativeScenery.vertices.slice(3));
    assert.equal(result.sceneryDrawRanges.full[0].native.elements, 3);
    assert.equal(result.sceneryDrawRanges.lod[0].native.offset, 12);
    assert.equal(result.sceneryDrawRanges.full[0].native.segments[0].span.start, 0);
    assert.equal(result.doors.sceneryDrawRanges.full[0].native.elements, 3);
    assert.equal(result.doors.sceneryDrawRangesAlpha.full[0].native.elements, 3);

    // Prepacked picking spans precede any rest-pose selectors in the same product.
    input.scene.planes[0].staticLocs[0].alpha = vertices;
    input.scene.planes[0].locations = [[2,1,1,10,0,[2]]];
    const mixed = new SdMapDataLoader().buildGeometry(input);
    assert.equal(mixed.animatedLocations[0].opaqueStart, vertices.length);
    assert.equal(mixed.animatedLocations[0].translucentStart, vertices.length);
});

test("far props collapse an interior edge, preserve the shell and rebase cached ranges", async () => {
    const loader = new SdMapDataLoader();
    const input = buildInput([[1, 1, 1]]);
    // A tetrahedron with two extra points on its sloping face in one 32-unit cell.
    const faces = [[0,1,2], [0,2,3], [0,3,1], [2,3,4], [3,1,4], [1,2,5], [2,4,5], [4,1,5]];
    input.scene.models[1] = {
        vertices: [0,0,0, 96,0,0, 0,96,0, 0,0,96, 36,36,24, 38,38,20],
        faces: faces.flatMap(face => [...face, 5400]), materials: {},
    };
    const square = {x:3200, z:3200};
    for (let i = 0; i < 2; i++) {
        const mesh = loader.buildGeometry(input);
        const {full, lod} = mesh.sceneryDrawRanges;
        assert.equal(full[0].native.elements, 8 * 3);
        assert.equal(lod[0].native.elements, 6 * 3);
        assert.equal(lod[0].native.offset, 8 * 12);
        assert.equal(mesh.nativeScenery.indices.length, 14 * 3);
        assert.equal(useLodRange(full[0], square, {x:3177,y:3201}, 23), false);
        assert.equal(useLodRange(full[0], square, {x:3176.99,y:3201}, 23), true);
        transfer(mesh);
    }
    // Cache the reduction in model space. Two placements must not overlap.
    input.scene.planes[0].locations.push([1, 3, 1, 10, 0, [1]]);
    const pair = new SdMapDataLoader().buildGeometry(input);
    const {vertices, indices} = pair.nativeScenery;
    const start = pair.sceneryDrawRanges.lod[0].native.offset / 4;
    const x = i => vertices[indices[i] * 3] >>> 17;
    assert.equal(x(start + 18) - x(start), 2 * 128);
    input.scene.models[1].faces.length = 7 * 4;
    assert.equal(new SdMapDataLoader().buildGeometry(input).sceneryDrawRanges.lod[0].native.elements, 2 * 21);
});

test("distant floor decorations respect obstruction, clipping and visible floor faces", async () => {
    const {isLowDetail} = await import("../web/render/loc/SceneLocs.js");
    const plane = {colors: [0], renderFlags: [4]};
    const decoration = {interactive: false, clipType: 0};
    assert.equal(isLowDetail(plane, 0, 0, decoration, 22), true);
    assert.equal(isLowDetail(plane, 0, 0, {...decoration, obstructsGround: true}, 22), false);
    assert.equal(isLowDetail(plane, 0, 0, {...decoration, clipType: 1}, 22), false);
    assert.equal(isLowDetail({}, 0, 0, decoration, 22), false);
    assert.equal(isLowDetail(plane, 0, 0, {interactive: true}, 10), true);
});

test("packed alpha and opaque commands rebase without detaching cached storage", () => {
    const loader = new SdMapDataLoader();
    const input = buildInput([[1,1,1],[1,10,1]]);
    input.scene.models[1] = {...model, faces: [...model.faces, ...model.faces], faceOpacities: {1:128}};
    for (let i = 0; i < 2; i++) {
        const mesh = loader.buildGeometry(input);
        for (const [j, tier] of [mesh.sceneryDrawRanges, mesh.sceneryDrawRangesAlpha].entries()) {
            assert.deepEqual(tier.full.map(r => r.native.offset), [12*j, 48+12*j]);
            assert.deepEqual(tier.lod.map(r => r.native.offset), [24+12*j, 72+12*j]);
            assert.deepEqual(tier.full.map(r => r.native.drawId), [j, 4+j]);
        }
        transfer(mesh);
    }
});

test("lit placements, rotations and animations retain their positions across chunk boundaries", () => {
    const input = buildInput([[1,1,1], [1,2,3], [1,4,2], [1,9,1], [2,10,2], [2,11,2]]);
    input.scene.planes[0].locations[2][4] = 1;
    const faces = [[0,1,2], [0,2,3], [0,3,1], [2,3,4], [3,1,4], [1,2,5], [2,4,5], [4,1,5]];
    input.scene.models[1] = {
        vertices: [0,0,0, 96,0,0, 0,96,0, 0,0,96, 36,36,24, 38,38,20],
        faces: faces.flatMap(face => [...face, 5400]), materials: {0: [3,0,1,2]},
    };
    for (const flags of [{}, {mergeNormals: true}, {contourGround: true}]) {
        input.scene.types[1] = {...type, ...flags};
        const loader = new SdMapDataLoader();
        const result = loader.buildGeometry(input);
        assertGeometry(input, result);
        assert.deepEqual(result.animatedLocations.map(loc => loc.index), [4,5]);
        assert.deepEqual(result.sceneryDrawRanges.full.map(r => r.chunk), [[0,0], [8,0]]);
        assert.deepEqual(loader.buildGeometry(input), result);
    }
});

test("the full square seeds the first loc-only rebuild before its upload is transferred", t => {
    const loader = new SdMapDataLoader();
    const pack = t.mock.method(SceneBuffer.prototype, "buildChunk");
    const input = buildInput();
    for (const plane of input.scene.planes) Object.assign(plane, {
        colors: Array(4096).fill(null), floorTextures: {}, overlays: {}, renderFlags: {},
    });
    const full = loader.buildGeometry({...input, locUpdate: undefined, scrollingLayers: new Set()});
    assert.equal(pack.mock.callCount(), 3);
    transfer(full);
    input.scene.planes[0].locations.shift();
    const result = loader.buildGeometry(input);
    assert.equal(pack.mock.callCount(), 4, "only the changed chunk was packed again");
    assertGeometry(input, result);
});

test("stored chunk views share the full upload and survive a restored square's first update", t => {
    const input = buildInput([[1,1,1], [2,2,1], [1,10,1], [1,18,1]]);
    for (const plane of input.scene.planes) Object.assign(plane, {
        colors: Array(4096).fill(0x3d2b0b), floorTextures: {}, overlays: {}, renderFlags: {},
    });
    const faces = [[0,1,2], [0,2,3], [0,3,1], [2,3,4], [3,1,4], [1,2,5], [2,4,5], [4,1,5]];
    input.scene.models[1] = {
        vertices: [0,0,0, 96,0,0, 0,96,0, 0,0,96, 36,36,24, 38,38,20],
        faces: faces.flatMap(face => [...face, 5400]), materials: {}, faceOpacities: {0: 128},
    };
    const squareId = (50 << 8) | 50;
    const loader = new SdMapDataLoader();
    const mesh = loader.buildGeometry({...input, locUpdate: undefined, scrollingLayers: new Set()});
    const chunks = getSceneChunkCache(loader).geometryView(squareId, mesh.nativeScenery.vertices, mesh.nativeScenery.indices);
    assert.equal(chunks.size, 3);
    assert.equal(getSceneChunkCache(loader).geometryView(squareId, mesh.nativeScenery.vertices.subarray(1), mesh.nativeScenery.indices), undefined);
    const hit = structuredClone({mesh, chunks});
    transfer(mesh);
    for (const [key, {fragment}] of hit.chunks) {
        const source = getSceneChunkCache(loader).chunksOf(squareId).get(key).fragment;
        assert.deepEqual(fragment.vertices, source.vertices);
        assert.deepEqual([...fragment.indices], [...source.indices]);
        assert.equal(fragment.indexBase, source.indexBase);
        assert.equal(fragment.vertices.buffer, hit.mesh.nativeScenery.vertices.buffer);
        assert.equal(fragment.indices.buffer, hit.mesh.nativeScenery.indices.buffer);
    }
    const restored = new SdMapDataLoader();
    getSceneChunkCache(restored).restore(squareId, hit.chunks, hit.mesh.nativeScenery);
    input.scene.planes[0].locations.shift();
    const expected = new SdMapDataLoader().buildGeometry(input);
    const pack = t.mock.method(SceneBuffer.prototype, "buildChunk");
    const updated = restored.buildGeometry(input);
    assert.equal(pack.mock.callCount(), 1);
    assert.deepEqual(updated, expected);
});

test("rigid model signatures are shared across chunks while placement height remains local", t => {
    const loader = new SdMapDataLoader();
    const hash = t.mock.method(loader.modelHashBuf, "ensureSize");
    const pack = t.mock.method(SceneBuffer.prototype, "buildChunk");
    const input = buildInput([[1,1,1], [1,9,1], [1,17,1]]);
    assertGeometry(input, loader.buildGeometry(input));
    const chunks = getSceneChunkCache(loader).chunksOf((50 << 8) | 50);
    assert.equal(new Set([...chunks.values()].map(c => c.signature[5])).size, 1);
    assert.equal(hash.mock.callCount(), 7, "one model signature plus full and distant grouping per chunk");
    pack.mock.resetCalls();
    const heights = input.scene.planes[0].heights;
    heights[1 * 64 + 1] = 128;
    input.heights.set("50,50", {planes: input.scene.planes});
    const updated = loader.buildGeometry(input);
    assert.deepEqual(updated.nativeScenery, new SdMapDataLoader().buildGeometry(input).nativeScenery);
    assert.equal(pack.mock.callCount(), 1 + 3);
});

test("ordinary placements share local lighting before contouring but merged normals stay independent", async () => {
    const {LocModelLoader} = await import("../web/rs/config/loctype/LocModelLoader.js");
    const {ModelData} = await import("../web/rs/model/ModelData.js");
    const loader = new LocModelLoader({getModel: () => ModelData.fromMesh(model)});
    const type = {id: 1, models: {10:[1]}};
    const a = await loader.getModel(type, 10, 0);
    assert.equal(await loader.getModel(type, 10, 0), a);
    assert.notEqual(await loader.getModel(type, 10, 1), a);
    assert.notEqual(await loader.getModel({...type, id:2, ambient:12}, 10, 0), a);
    const shared = {...type, id:3, mergeNormals:true};
    const first = await loader.getModel(shared, 10, 0);
    const other = await loader.getModel(shared, 10, 0);
    assert.notEqual(first, other);
    assert.equal(first.normals, other.normals);
    assert.equal(first.verticesX, other.verticesX);
    ModelData.mergeNormals(first, first.copy(), 0, 0, 0, true);
    assert.equal(first.faceRenderTypes[0], 2);
    assert.equal(other.faceRenderTypes, undefined);
    assert.equal(other.mergedNormals, undefined);
    assert.equal((await loader.getModel(shared, 10, 0)).mergedNormals, undefined);
    loader.clearCache();
    assert.notEqual(await loader.getModel(type, 10, 0), a);
});

test("roof masks cut one upper tile in both terrain and scenery draw lists", async () => {
    const {RoofCutaway, roofRangeVisible} = await import("../web/render/RoofCutaway.js");
    const {drawTerrain, filterSceneryRanges} = await import("../web/render/render/draw2.js");
    const input = buildInput([]);
    const {scene} = input;
    Object.assign(input, {level:1, locUpdate:undefined, scrollingLayers:new Set(), roofCutawayGeometry:true});
    for (const plane of scene.planes) {
        Object.assign(plane, {colors:Array(4096).fill(null), floorTextures:{}, overlays:{}, renderFlags:{}});
    }
    const upper = scene.planes[1];
    upper.colors[2 * 64 + 3] = upper.colors[3 * 64 + 3] = 0x3d2b0b;
    upper.locations = [[1,2,3,12,0,[1]], [1,3,3,12,0,[1]], [1,4,3,0,0,[1]]];
    const loader = new SdMapDataLoader();
    const mesh = loader.buildGeometry(input);
    assert.equal(mesh.roofTerrainPlanes[3 * 64 + 2], 2);
    assert.equal(mesh.roofLocPlanes[3 * 64 + 2], 4, "a first-floor roof has cull plane 2");
    assert.equal(mesh.roofLocPlanes[3 * 64 + 4], 32, "walls use attachment bits");
    assert.deepEqual(mesh.sceneryDrawRanges.full.map(r => r.roofTile), [[2,3],[3,3],[4,3]]);
    const map = {...mesh, x:3200, z:3200, opaqueRanges:[[0,mesh.opaqueEnd]]};
    const cutaway = new RoofCutaway();
    const manager = {getMapForWorldTile: () => map};
    cutaway.update(manager, [{x:3202,y:3203,plane:1},{x:3202,y:3203,plane:0}]);
    const roofMask = cutaway.getMask(map);
    assert.equal(roofMask.planes[3 * 64 + 2], 1);
    assert.equal(roofRangeVisible({roofTile:[2,3]}, 0, 3, roofMask), true);
    assert.equal(roofRangeVisible({roofTile:[3,3]}, 2, 1, roofMask), false);
    const point = {x:3202,y:3203};
    const gl = {drawElements(_a,_b,_c,offset) { this.drawn.push(offset); }, drawn:[]};
    drawTerrain(gl, map, point, 25, () => true, 23, 3, roofMask);
    assert.deepEqual(gl.drawn, [mesh.drawRanges[1].offset]);
    const culling = {map, point, lodDistance:23, roofPlaneLimit:3, roofMask};
    const visible = () => true;
    assert.deepEqual(filterSceneryRanges(map, visible, undefined, culling).map(c => c.elements), [6,3]);
    cutaway.update(manager, [{x:3202,y:3203,plane:0}]);
    assert.equal(cutaway.revision, 1, "the same mask keeps its revision");
    cutaway.update(manager, undefined);
    assert.equal(cutaway.revision, 2);
    assert.equal(cutaway.getMask(map), undefined);
});

test("stock roof cutoff keeps actors' logical plane and filters the loaded upper storeys", async () => {
    const {computeRoofPlaneLimit} = await import("../web/game/roof/RoofVisibility.js");
    const {computeTileAt} = await import("../web/render/render/interact/menu2.js");
    const {resolveScenery} = await import("../web/scene_geometry.js");
    const {drawTerrain, filterSceneryRanges} = await import("../web/render/render/draw2.js");
    const input = buildInput([[1, 2, 3]]);
    const {scene} = input;
    Object.assign(input, {allPlanes: true, locUpdate: undefined, scrollingLayers: new Set()});
    for (const plane of scene.planes) {
        Object.assign(plane, {present: new Uint8Array(4096), colors: Array(4096).fill(null), floorTextures: {}, overlays: {}, renderFlags: {}});
    }
    scene.planes[0].present[2 * 64 + 3] = scene.planes[1].present[2 * 64 + 3] = 1;
    scene.planes[0].colors[2 * 64 + 3] = 0x3d2b0b;
    scene.planes[1].colors[2 * 64 + 3] = 0x3d2b0b;
    scene.planes[1].locations = [[1, 2, 3, 12, 0, [1]]];
    scene.planes[1].present[4 * 64 + 3] = 1;
    scene.planes[1].colors[4 * 64 + 3] = 0x3d2b0b;
    scene.planes[0] = resolveScenery(scene, 0, {}, [], true).plane;
    const mesh = new SdMapDataLoader().buildGeometry(input);
    assert.deepEqual(mesh.drawRanges.map(range => range.planeCullLevel), [0, 1]);
    assert.deepEqual(mesh.sceneryDrawRanges.full.map(range => range.planeCullLevel), [0, 2]);
    const point = {x: 3202, y: 3203};
    const map = {...mesh, x: 3200, z: 3200, opaqueRanges: [[0, mesh.opaqueEnd]],
        getLocalTileSpan: () => 64,
        getRenderBaseTileX: () => 3200, getRenderBaseTileY: () => 3200,
        getTileRenderFlag: (_plane, x, y) => x === 1 && y === 2 ? 4 : 0};
    const manager = {getMapForWorldTile: () => map};
    const state = {playerRawPlane: 0, cameraTile: {x: 3200, y: 3201}, playerTile: point, targetTile: point};
    assert.equal(computeRoofPlaneLimit(manager, 3, {...state, cameraPitch: 309}), 0);
    assert.equal(computeRoofPlaneLimit(manager, 3, {...state, cameraPitch: 310}), 3);
    assert.equal(computeRoofPlaneLimit(manager, 3, {...state, cameraPitch: 350, playerTile: {x: 3201, y: 3202}}), 0);
    assert.equal(computeRoofPlaneLimit(manager, 3, {...state, cameraPitch: 350, roofsHidden: true, playerRawPlane: 1}), 1);

    const gl = {drawElements(_a, _b, _c, offset) { this.drawn.push(offset); }, drawn: []};
    drawTerrain(gl, map, point, 25, () => true, 23, 0);
    assert.deepEqual(gl.drawn, [mesh.drawRanges[0].offset]);
    const visible = () => true;
    const culling = {map, point, lodDistance: 23, roofPlaneLimit: 0};
    assert.deepEqual(filterSceneryRanges(map, visible, undefined, culling).map(c => c.elements), [3]);
    const host = {mapManager: {visibleMaps: [map], visibleMapCount: 1}, getPlayerRawPlane: () => 0, roofPlaneLimit: 0};
    const ray = {eye: [3204.25, 5, 3203.25], direction: [0, -1, 0], near: 0, far: 10};
    assert.equal(computeTileAt(host, ray), undefined);
    host.roofPlaneLimit = 3;
    assert.equal(computeTileAt(host, ray), undefined);
    host.getPlayerRawPlane = () => 1;
    assert.deepEqual(computeTileAt(host, ray), {x: 3204, y: 3203, plane: 1});
});

test("restored fragments survive an evicted edit, rebase and reject displaced views", () => {
    const original = new SdMapDataLoader(), input = buildInput();
    const squareId = (50 << 8) | 50;
    const {nativeScenery: mesh} = original.buildGeometry(input);
    const chunks = getSceneChunkCache(original).geometryView(squareId, mesh.vertices, mesh.indices);
    const loader = new SdMapDataLoader();
    const cache = getSceneChunkCache(loader);
    cache.maxSquares = 1;
    cache.restore(squareId, chunks, mesh);
    assert.equal(cache.chunksOf(squareId),chunks);
    cache.store(1,new Map());
    assert.equal(cache.chunksOf(squareId),undefined);
    const copied = structuredClone({mesh,chunks});
    cache.restore(squareId,copied.chunks,copied.mesh);
    const tree = buildInput([[2,2,1],[2,9,1],[1,17,1]]);
    const edited = loader.buildGeometry(tree);
    assert.deepEqual(edited,new SdMapDataLoader().buildGeometry(tree));
    transfer(edited);
    assertGeometry(input,loader.buildGeometry(input));
    cache.clear();
    const first = chunks.values().next().value;
    assert.ok(first.signature instanceof Float64Array);
    assert.equal(first.signature.byteLength, first.signature.buffer.byteLength);
    const layout = first.layout;
    delete first.layout;
    cache.restore(squareId,chunks,mesh);
    assert.equal(cache.chunksOf(squareId),undefined);
    first.layout = layout;
    first.indexOffset++;
    cache.restore(squareId,chunks,mesh);
    assert.equal(cache.chunksOf(squareId),undefined);
});

test("closing a partially packed chunk leaves the previous fragments and the next writer independent", t => {
    const loader = new SdMapDataLoader();
    const input = buildInput([[1,1,1],[1,9,1]]);
    const base = loader.buildGeometry(input);
    const previous = [...getSceneChunkCache(loader).squares.values()][0].chunks;
    const writes = t.mock.method(SceneBuffer.prototype, "addModelGroup");
    input.scene.models[1] = {...model, faces: [0,1,2,7112]};
    input.scene.models[1].materials = {};
    const steps = loader.buildGeometrySteps(input);
    while (!writes.mock.callCount()) assert.equal(steps.next().done, false);
    steps.return();
    assert.equal([...getSceneChunkCache(loader).squares.values()][0].chunks, previous);
    transfer(base);
    const retry = loader.buildGeometry(input);
    assert.deepEqual(retry, new SdMapDataLoader().buildGeometry(input));
    assert.notEqual(writes.mock.calls[0].this.faceScratch, writes.mock.calls[1].this.faceScratch);
    const fragment = [...previous.values()][0].fragment;
    for (const command of fragment.commands.sceneryCommands) {
        for (const instance of command.instances) {
            assert.ok(!("model" in instance || "faces" in instance || "parts" in instance));
        }
    }
});

test("alternating edits, animation changes and reordered placements match a fresh build after transfer", t => {
    const loader = new SdMapDataLoader();
    const pack = t.mock.method(SceneBuffer.prototype, "buildChunk");
    function check(positions, misses, animated = true) {
        const input = buildInput(positions);
        if (!animated) input.scene.types[2] = type;
        const fresh = new SdMapDataLoader().buildGeometry(input);
        pack.mock.resetCalls();
        const actual = loader.buildGeometry(input);
        assert.equal(pack.mock.callCount(), misses);
        assert.deepEqual(actual, fresh);
        if (actual.nativeScenery) transfer(actual);
    }
    const a = [1,1,1], b = [2,9,1], c = [1,17,1], d = [2,25,1];
    check([a,b,c,d], 4);
    check([a,b,c,d], 0);
    check([[1,2,1],b,[1,18,1],d], 2);
    check([d,c,b,a], 2);
    check([a,b,c,d], 0);
    check([a,b,c,d], 2, false);
    check([], 0);
    assert.equal(getSceneChunkCache(loader).bytes, 0);
    check([a,b,c,d], 4);
});

test("worker state replacement and special paths isolate the ordinary square", t => {
    const loader = new SdMapDataLoader(), a = {}, b = {};
    const input = buildInput();
    const pack = t.mock.method(SceneBuffer.prototype, "buildChunk");
    function build(state, flags) {
        const steps = loader.buildGeometrySteps({...input, ...flags}, undefined, undefined, undefined, state);
        finishBuild(steps);
    }
    build(a);
    const cache = getSceneChunkCache(a), chunks = cache.chunksOf(lumbridge);
    assert.equal(chunks.size, 3);
    for (const flags of [{instance:true}, {worldEntity:true}, {instance:true,worldEntity:true},
        {overrideRenderPos:[0,0]}, {minimapOnly:true}, {farOnly:true}, {locUpdate:"door"}]) {
        build(a, flags);
        assert.equal(cache.chunksOf(lumbridge), chunks);
    }
    assert.equal(pack.mock.callCount(), 3);
    assert.equal(getSceneChunkCache(b).bytes, 0);
    build(b);
    assert.equal(pack.mock.callCount(), 6);
    assert.notEqual(getSceneChunkCache(b).chunksOf(lumbridge), chunks);
    build(b, {pendingChange:true});
    assert.equal(pack.mock.callCount(), 6);
});

test("preflight accounts for compact geometry and signatures before allocating a replacement", t => {
    const loader = new SdMapDataLoader(), input = buildInput();
    const cache = getSceneChunkCache(loader);
    const first = loader.buildGeometry(input);
    const chunks = [...cache.chunksOf(lumbridge).values()];
    const {vertices, indices} = first.nativeScenery;
    const stored = cache.geometryView(lumbridge, vertices, indices);
    const expected = vertices.byteLength + indices.byteLength + chunks.reduce((n,c) => n + c.signature.byteLength, 0);
    assert.equal(cache.bytes, expected);
    for (const c of chunks) {
        assert.equal(c.fragment.vertices.buffer, chunks[0].fragment.vertices.buffer);
        assert.equal(c.fragment.indices.buffer, chunks[0].fragment.indices.buffer);
        assert.notEqual(c.fragment.vertices.buffer, vertices.buffer);
        assert.notEqual(c.fragment.indices.buffer, indices.buffer);
    }
    const keep = t.mock.method(SceneBuffer.prototype, "chunkFragments");
    cache.maxBytes = expected;
    assert.deepEqual(loader.buildGeometry(input), first);
    assert.equal(cache.bytes, expected);
    cache.maxBytes--;
    assert.deepEqual(loader.buildGeometry(input), first);
    assert.equal(keep.mock.callCount(), 1);
    assert.equal(cache.bytes, 0);
    assert.equal(cache.chunksOf(lumbridge), undefined);
    assert.equal(cache.restore(lumbridge, stored, first.nativeScenery), undefined);
    const view = new Uint8Array(expected).subarray(0,1);
    cache.store(1, new Map([[0, {signature:new Float64Array(1),fragment:{vertices:view,indices:new Int32Array()}}]]));
    assert.equal(cache.bytes, 0, "a small view still retains all of its backing buffer");
});

test("malformed persisted candidates and legacy signatures cannot seed a new square", () => {
    const loader = new SdMapDataLoader();
    const {nativeScenery:mesh} = loader.buildGeometry(buildInput());
    const chunks = getSceneChunkCache(loader).geometryView(lumbridge, mesh.vertices, mesh.indices);
    const cache = new SceneChunkCache();
    assert.equal(cache.restore(1, {size:1}, mesh), undefined);
    for (const corrupt of [
        c => { c.signature = "legacy"; },
        c => { c.signature = new Float64Array(9); },
        c => { c.fragment.indexBase++; },
        c => { c.fragment.commands.animatedLocations[0].index = -1; },
        c => { c.fragment.commands.sceneryCommands[0].instances[0] = null; },
        c => { c.fragment.commands.opaque.full[0].native.offset = -4; },
        c => { c.fragment.vertices = c.fragment.vertices.slice(); },
    ]) {
        const row = structuredClone({mesh,chunks});
        corrupt(row.chunks.values().next().value);
        cache.restore(1, row.chunks, row.mesh);
        assert.equal(cache.bytes, 0);
        assert.equal(cache.chunksOf(1), undefined);
    }
    assert.equal(cache.restore(1, chunks, mesh), true);
});

test("diagnostics separate legacy, draw layout, material, placement and lit mesh rejection", t => {
    const loader = new SdMapDataLoader(), input = buildInput([[1,1,1]]);
    const previous = globalThis.sceneProbe, events = [];
    t.after(() => { globalThis.sceneProbe = previous; });
    globalThis.sceneProbe = {count(name) {events.push(name);}, span() {}, peak() {}};
    const check = reason => {
        events.length = 0;
        loader.buildGeometry(input);
        assert.ok(events.includes("chunk." + reason), reason);
    };
    check("miss");
    const first = getSceneChunkCache(loader).chunksOf(lumbridge).values().next().value;
    assert.equal(first.signature.length, 31);
    assert.deepEqual([...first.signature.slice(0,5)], [0,12329,12,0,0]);
    first.signature = "legacy";
    check("reject.legacy");
    input.minimizeDrawCalls = true;
    check("reject.layout");
    input.scrollingLayers = new Set([1]);
    check("reject.layout");
    input.layers.set(4, 2);
    check("reject.layout");
    input.layers = new Map([...input.layers].reverse());
    check("reject.layout");
    input.scene.types[3] = type;
    input.scene.planes[0].locations[0][0] = 3;
    check("reject.placement");
    input.scene.types[3] = {...type, retexture:{3:4}};
    check("reject.mesh");
    check("match");
});

test("VIS_BELOW keeps cached roof models and animated scenery visible across roof toggles", async t => {
    const {resolveScenery} = await import("../web/scene_geometry.js");
    const {filterSceneryRanges} = await import("../web/render/render/draw2.js");
    const input = buildInput([]);
    Object.assign(input, {allPlanes: true, roofCutawayGeometry: true, scrollingLayers: new Set()});
    const {scene} = input;
    const upper = scene.planes[3];
    upper.locations = [[1, 2, 3, 12, 0, [1]], [1, 3, 3, 12, 0, [1]], [2, 4, 3, 10, 0, [2]]];
    upper.renderFlags = {[2 * 64 + 3]: 8, [4 * 64 + 3]: 8};
    scene.planes[0] = resolveScenery(scene, 0, {}, [], true).plane;
    const loader = new SdMapDataLoader();
    const pack = t.mock.method(SceneBuffer.prototype, "buildChunk");
    const mesh = loader.buildGeometry(input);
    assert.equal(mesh.roofLocPlanes[3 * 64 + 2], 0);
    assert.equal(mesh.roofLocPlanes[3 * 64 + 3], 1 << 3);
    assert.equal(mesh.animatedLocations[0].planeCullLevel, 0);
    const map = {...mesh, x: 3200, z: 3200};
    const point = {x: 3202, y: 3203};
    for (const roofPlaneLimit of [0, 3, 1]) {
        const visible = filterSceneryRanges(map, () => true, undefined, {map, point, lodDistance: 23, roofPlaneLimit});
        assert.equal(visible.length, roofPlaneLimit === 3 ? 2 : 1);
    }
    assert.deepEqual(loader.buildGeometry(input).sceneryDrawRanges, mesh.sceneryDrawRanges);
    assert.equal(pack.mock.callCount(), 1);
});

test("obsolete rest headers cannot seed a rebuild with the wrong depth layers", t => {
    const input = buildInput([[2, 2, 1]]);
    input.scene.planes[0].locations[0].push(2, 3);
    Object.assign(input, {allPlanes: true, scrollingLayers: new Set()});
    input.scene.models[2] = {...model, faces: [...model.faces, ...model.faces], faceOpacities: {1: 128}};
    input.scene.planes[3].renderFlags = {[2 * 64 + 1]: 8};
    const loader = new SdMapDataLoader();
    const pack = t.mock.method(SceneBuffer.prototype, "buildChunk");
    const mesh = loader.buildGeometry(input);
    const chunks = getSceneChunkCache(loader).geometryView(lumbridge, mesh.nativeScenery.vertices, mesh.nativeScenery.indices);
    function headers(data) {
        const words = data.nativeScenery.modelTextureData;
        return [data.sceneryDrawRanges, data.sceneryDrawRangesAlpha].map(tier => {
            const offset = words[tier.ungrouped[0].native.drawId * 4] * 4;
            return [words[offset] >>> 14, words[offset + 2] & 7, words[offset + 2] >> 6 & 3];
        });
    }
    assert.deepEqual(headers(mesh), [[3, 1, 0], [3, 1, 0]]);
    for (const {fragment} of chunks.values()) {
        for (const cmd of fragment.commands.sceneryCommands) {
            Object.assign(cmd.instances[0], {level: 0, priority: 0, planeCullLevel: 0});
        }
    }
    const fresh = new SdMapDataLoader();
    assert.equal(getSceneChunkCache(fresh).restore(lumbridge, chunks, mesh.nativeScenery), undefined);
    const recovered = fresh.buildGeometry(input);
    assert.deepEqual(headers(recovered), headers(mesh));
    assert.deepEqual(recovered.nativeScenery.vertices, mesh.nativeScenery.vertices);
    assert.deepEqual(recovered.nativeScenery.indices, mesh.nativeScenery.indices);
    assert.equal(pack.mock.callCount(), 2);
});

test("cached triangles retain signed bias across a partial rebuild and reject mismatched views", () => {
    const input = buildInput([[1, 1, 1], [2, 10, 1]]);
    input.scene.models[1] = {...model, faceBias: Int8Array.of(2)};
    const loader = new SdMapDataLoader();
    const mesh = loader.buildGeometry(input).nativeScenery;
    const chunks = getSceneChunkCache(loader).geometryView(lumbridge, mesh.vertices, mesh.indices, mesh.faceBias);
    const copy = structuredClone({mesh, chunks});
    const restored = new SdMapDataLoader();
    assert.ok(getSceneChunkCache(restored).restore(lumbridge, copy.chunks, copy.mesh));
    assert.deepEqual(restored.buildGeometry(input).nativeScenery.faceBias, mesh.faceBias);
    input.scene.models[1].faceBias[0] = -3;
    const changed = restored.buildGeometry(input).nativeScenery.faceBias;
    assert.ok(changed.includes(-3) && !changed.includes(2));
    const first = copy.chunks.values().next().value.fragment;
    first.faceBias = first.faceBias.slice();
    assert.equal(new SceneChunkCache().restore(lumbridge, copy.chunks, copy.mesh), undefined);
});
