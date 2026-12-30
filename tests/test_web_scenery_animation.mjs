import assert from "node:assert/strict";
import test from "node:test";

import { makeGeometry } from "../web/render/loader/SdMapDataLoader.js";
import { resolveScenery } from "../web/scene_geometry.js";
import { SdMapDataLoader } from "../web/render/loader/SdMapDataLoader.js";
import { Dat2CacheLoaderFactory } from "../web/rs/cache/loader/Dat2CacheLoaderFactory.js";
import { LocModelLoader } from "../web/rs/config/loctype/LocModelLoader.js";
import { ModelData, renderMesh } from "../web/rs/model/ModelData.js";

test("scenery worker keeps the placement index when submitting native alpha poses", async t => {
    const mesh = {
        vertices: [0, 0, 0, 128, 0, 0, 0, -128, 0],
        faces: [0, 1, 2, 0],
        materials: {},
        hasFaceSkins: true,
    };
    const scene = {
        square: [0, 0],
        planes: [{
            heights: Int16Array.from({length: 4096}, (_, tile) => (tile >> 6) >= 6 ? 256 : 0),
            locations: [[1, 1, 1, 10, 0, [1]], [2, 2, 1, 10, 1, [1]], [2, 7, 1, 10, 1, [1]]],
        }],
        models: { 1: mesh },
        types: {
            1: { width: 1, length: 1, resize: [128, 128, 128], offset: [0, 0, 0], recolor: {} },
            2: { width: 1, length: 1, resize: [64, 128, 256], offset: [7, 3, -5], recolor: {}, seqId: 478, contourGround: true },
        },
    };
    const rest = makeGeometry(scene, 0, new Map(), () => 0, 1);
    t.mock.method(Dat2CacheLoaderFactory.prototype, "getLocTypeLoader", () => ({
        init: async () => {}, load: id => ({id, models: {10: [1]}, contourGroundType: 1}),
    }));
    t.mock.method(Dat2CacheLoaderFactory.prototype, "getSeqTypeLoader", () => ({
        get: async () => ({frameIds: [7, 7], frameLengths: [6, 7], frameStep: -1}),
    }));
    const bake = t.mock.method(LocModelLoader.prototype, "getModelAnimated", async (_, shape, rotation, seqId) => ({
        verticesCount: 3, faceCount: 1, verticesX: [17, 0, 0], verticesY: [1, 0, -128],
        verticesZ: [-35, -128, 0], indices1: [0], indices2: [1], indices3: [2], faceColors1: [0], faceColors2: [0], faceColors3: [0],
        faceAlphas: Int8Array.of(seqId === -1 ? 0 : -128),
    }));
    let message;
    globalThis.self = { postMessage: result => { message = result; } };
    t.after(() => { delete globalThis.self; });
    await import("../web/game/worker/RenderDataWorker.js");
    await self.onmessage({data: {id: 0, operation: "initCache",
        payload: {cache: {2: {}, 5: {}, 9: {}}, transparentTextureIds: []}}});
    assert.ifError(message.error);
    await self.onmessage({ data: {
        id: 1,
        operation: "load",
        payload: {loader: "scenery-animations", input: {
            scene, level: 0, layers: new Map(), heights: new Map([
                ["0,0", scene],
            ]),
            locations: [1, 2].map(index => ({index, opaqueCount: rest.opaqueEnd, translucentCount: rest.animatedLocations[0].translucentCount})),
        },
    } } });
    assert.ifError(message.error);
    const [animation, repeated] = message.result;
    assert.equal(repeated.geometry, animation.geometry);
    assert.deepEqual(animation.offset, [2.5, 0, 1.5]);
    assert.deepEqual(repeated.offset, [7.5, 0, 1.5]);
    assert.equal(bake.mock.callCount(), 2); // One distinct pose and the rest model.
    assert.notEqual(animation.locsAnimated[0], repeated.locsAnimated[0]);
    assert.equal(repeated.groundPlane, 0);
    assert.equal(repeated.bounds.min[1] - animation.bounds.min[1], 2);
    assert.notEqual(repeated.key, animation.key);
    const {vertices, indices, ranges} = animation.geometry;
    assert.deepEqual(ranges, [[[0, 0, 1], [0, 3, 1]], [[0, 0, 1], [0, 3, 1]], [[12, 3, 1], [24, 0, 1]]]);
    assert.equal(animation.index, 1);
    assert.deepEqual(animation.durations, [120, 140]);
    assert.equal(animation.baseFrame, 2);
    assert.equal(animation.looping, false);
    const i = indices[0] * 3;
    assert.deepEqual([vertices[i] >>> 17, vertices[i+1] & 32767, vertices[i+2] >>> 17],
        [16384 + 17, 16384 - 1, 16384 - 35]);
    assert.equal((vertices[i+2] >>> 9) & 255, 128);
});

test("ground-level scenery includes a forced flame at its original height", () => {
    const flame = [4192, 1, 1, 10, 0, [2261]];
    const upperScenery = [2, 1, 2, 10, 0, [2261]];
    const scene = {
        planes: [
            { locations: [], heights: Array(4096).fill(0), colors: Array(4096).fill(null), floorTextures: {}, overlays: {} },
            {
                locations: [flame, upperScenery], renderFlags: { 65: 8 },
                heights: Array(4096).fill(240), colors: Array(4096).fill(null), floorTextures: {}, overlays: {},
            },
        ],
        types: { 4192: { width: 1, length: 1, resize: [128, 128, 128], offset: [0, 0, 0], recolor: {}, seqId: 475 } },
        models: { 2261: { vertices: [0, 0, 0, 128, 0, 0, 0, 0, 128], faces: [0, 1, 2, 5400], materials: {} } },
    };
    const { plane } = resolveScenery(scene, 0, {});
    assert.deepEqual(plane.locations, [[...flame, 4192, 1]]);
    scene.planes[0] = plane;
    const result = makeGeometry(scene, 0, new Map(), (_x, _z, mapLevel) => mapLevel * 240 / 128, 0);
    assert.equal(((result.nativeScenery.vertices[1] & 32767) - 16384) / 128, 240 / 128 - 1.5);
});

test("a forced sequence matches the placed multiloc slot before resolving the drawn form", () => {
    const scene = {
        square: [50, 50],
        planes: [{locations: [
            [24970, 5, 21, 10, 0, [], {77: [2261]}],
            [24970, 5, 21, 10, 1, [], {77: [2261]}],
        ]}],
        types: {24970: {multiloc: {varbit: 17, varp: null, variants: [77], fallback: null}}},
    };
    const override = {x: 3205, y: 3221, level: 0, shape: 10, rotation: 0, locId: 24970, seqId: -1};
    const {plane} = resolveScenery(scene, 0, {}, [override]);
    assert.deepEqual(plane.locations, [
        [77, 5, 21, 10, 0, [2261], 24970, 0, -1],
        [77, 5, 21, 10, 1, [2261], 24970, 0],
    ]);
    assert.equal(scene.planes[0].locations[0].length, 7);
});

test("roof scenery emits both windings for the culled scenery pass", () => {
    const scene = {
        planes: [{ locations: [[1, 1, 1, 12, 0, [1]], [1, 1, 1, 10, 0, [1]]] }],
        models: { 1: { vertices: [0, 0, 0, 128, 0, 0, 0, 0, 128], faces: [0, 1, 2, 5400], materials: {} } },
        types: { 1: { width: 1, length: 1, resize: [128, 128, 128], offset: [0, 0, 0], recolor: {} } },
    };
    const roof = makeGeometry(scene, 0, new Map(), () => 0, 0).nativeScenery;
    const scenery = makeGeometry(scene, 0, new Map(), () => 0, 1).nativeScenery;
    assert.deepEqual(roof.vertices.slice(0, 9), scenery.vertices.slice(0, 9));
    assert.deepEqual([...scenery.indices.slice(0, 3)], [0, 1, 2]);
    assert.deepEqual([...roof.indices.slice(0, 6)], [0, 1, 2, 2, 1, 0]);
});

test("mirrored scenery reverses winding and keeps UVs on their original vertices", () => {
    const mesh = {
        vertices: [0, 0, 0, 128, 0, 0, 0, 0, 128],
        faces: [0, 1, 2, 5400],
        materials: { 0: [3, 0, 1, 2] },
    };
    const type = { width: 1, length: 1, resize: [128, 128, 128], offset: [0, 0, 0], recolor: {}, retexture: {} };
    const scene = { planes: [{ locations: [[1, 31, 31, 10, 0, [1]]] }], models: { 1: mesh }, types: { 1: type } };
    const layers = new Map([[3, 0]]);
    const corners = () => {
        const {vertices, indices} = makeGeometry(scene, 0, layers, () => 0, 0).nativeScenery;
        return Array.from(indices.slice(0, 3), id => {
            const [a,b,c] = vertices.subarray(id * 3, id * 3 + 3);
            return [(a >>> 17) - 16384, (b & 32767) - 16384, (c >>> 17) - 16384,
                a & 131071, c & 63, b >>> 22];
        });
    };
    const regular = corners();
    type.mirror = true;
    assert.deepEqual(corners(), regular.reverse().map(([x,y,z,...uv]) => [x,y,-128-z,...uv]));
});

test("native mirrored animation submits the lit model's UVs in rendered face order", async () => {
    function createModel() {
        return Object.assign(new ModelData(), {
            verticesCount: 3, usedVertexCount: 3, faceCount: 1,
            verticesX: Int32Array.of(0, 128, 0), verticesY: Int32Array.of(0, 0, 0),
            verticesZ: Int32Array.of(0, 0, 128),
            indices1: Int32Array.of(0), indices2: Int32Array.of(1), indices3: Int32Array.of(2),
            faceTextures: Int16Array.of(3), faceColors: Uint16Array.of(5400),
        });
    }
    const type = {id: 1, models: {10: [1]}, isRotated: true};
    const loader = new LocModelLoader({getModel: async () => createModel()}, {
        seqTypeLoader: {get: async () => ({frameIds: [0], frameLengths: [1], frameStep: 1})},
        seqFrameLoader: {load: async () => undefined},
    });
    const builder = {locTypeLoader: {init: async () => {}, load: () => type}, locModelLoader: loader};
    const scene = {
        planes: [{locations: []}],
        models: {1: renderMesh(createModel())},
        types: {1: {width: 1, length: 1, resize: [128, 128, 128], offset: [0, 0, 0],
            recolor: {}, retexture: {}, mirror: true, seqId: 1}},
    };
    for (let rotation = 0; rotation < 4; rotation++) {
        scene.planes[0].locations[0] = [1, 31, 31, 10, rotation, [1]];
        scene.square = [0, 0];
        scene.planes[0].heights = new Int32Array(4096);
        const [track] = await new SdMapDataLoader().sceneryAnimations({sceneBuilder: builder},
            {scene, level: 0, layers: new Map([[3, 0]]), heights: new Map([["0,0", scene]])}, [{index: 0}]);
        const {vertices, indices} = track.geometry;
        const uvs = Array.from(indices).flatMap(index => {
            const a = vertices[index * 3], c = vertices[index * 3 + 2];
            return [(1024 - (((c & 31) << 6) | ((a >>> 11) & 63))) / 64, (1024 - (a & 2047)) / 64];
        });
        assert.deepEqual(uvs, [0, 0, 1, 0, 0, 1]);
    }
});

test("ordinary animation groups share local poses without sharing placement clocks or overrides", async () => {
    const {LocAnimated} = await import("../web/render/loc/LocAnimated.js");
    const {animationTrack} = await import("../web/scene_actor.js");
    const type = {width: 1, length: 1, seqId: 41, seqRandomStart: true};
    const placements = [
        [1, 5, 5, 10, 0, [7]], [1, 7, 5, 10, 0, [7], 1, 0, 41],
        [1, 5, 5, 10, 1, [7]], [1, 6, 5, 10, 0, [7], 1, 0, 42],
        [2, 5, 6, 10, 0, [7], 1, 0], [1, 8, 5, 10, 0, [7], 1, 0, -1],
        [1, 8, 6, 10, 0, [8]],
    ];
    const scene = {square: [0, 0], types: {1: type, 2: {...type, seqId: null}},
        planes: [{locations: placements, heights: new Int16Array(4096)}]};
    const input = {scene, level: 0, heights: new Map(), layers: new Map([[3, 0]]), scrollingLayers: new Set([0])};
    const calls = [];
    const state = {sceneBuilder: {
        locTypeLoader: {init() {}, load: id => ({id, models: {10: [7]}})},
        locModelLoader: {
            seqTypeLoader: {get: () => ({frameIds: [1, 2, 1], frameLengths: [2, 4, 1], frameStep: 2})},
            getModelAnimated(type, shape, rotation, seqId, frame) {
                calls.push([type.id, rotation, seqId, frame]);
                return {verticesX: [0, 128, 0], verticesY: [0, 0, -128], verticesZ: [0, 0, 0],
                    faceCount: 1, indices1: [0], indices2: [1], indices3: [2], faceTextures: [3], uvs: Float32Array.of(0,0,1,0,0,1),
                    faceColors1: [100], faceColors2: [100], faceColors3: [-1]};
            },
        },
    }};
    const loader = new SdMapDataLoader();
    const ranges = placements.map((_, index) => ({index, opaqueStart: index * 27, opaqueCount: 27}));
    const tracks = await loader.sceneryAnimations(state, input, ranges);
    assert.deepEqual(tracks.map(track => track.index), [0, 1, 2, 3, 4]);
    assert.equal(new Set(tracks.map(track => track.geometry)).size, 4);
    assert.equal(calls.length, 8);
    const [one, two] = tracks;
    assert.equal(one.geometry, two.geometry);
    assert.notEqual(one.geometryKey, two.geometryKey);
    assert.equal(one.randomStart, true);
    assert.equal(two.randomStart, false);
    assert.equal(one.usesScrollingTexture, true);
    assert.deepEqual(one.durations, [40, 80, 20]);
    assert.equal(one.loopStart, 1);
    assert.equal(one.baseFrame, undefined);
    assert.equal(one.geometry.ranges[0][0], one.geometry.ranges[2][0]);
    for (const track of [one, two]) track.timeline = animationTrack(track.durations, track.loopStart, null, []);
    one.started = 0;
    two.started = 50;
    LocAnimated.update(one, 60);
    LocAnimated.update(two, 60);
    assert.deepEqual([one.locsAnimated[0].frame, two.locsAnimated[0].frame], [1, 0]);
    const residentAnimations = new Set(tracks.map(track => track.geometryKey));
    const refreshed = await loader.sceneryAnimations(state, {...input, residentAnimations}, ranges);
    assert.ok(refreshed.every(track => track.resident && !track.geometry));
    assert.equal(calls.length, 8);
    const controller = new AbortController();
    controller.abort();
    await assert.rejects(loader.sceneryAnimations(state, input, ranges, controller.signal), {name: "AbortError"});
});

test("double decorations use both rotations and pick at the wall anchor before the render nudge", async () => {
    const calls = [];
    const sceneBuilder = {
        locTypeLoader: {init() {}, load: id => ({id, models: {4: [7]}})},
        locModelLoader: {
            seqTypeLoader: {get: () => ({frameIds: [7], frameLengths: [4], frameStep: 1})},
            getModelAnimated(type, shape, rotation) {
                calls.push([shape, rotation]);
                return {verticesX: [0, 128, 0], verticesY: [0, 0, -128], verticesZ: [0, 0, 0],
                    faceCount: 1, indices1: [0], indices2: [1], indices3: [2],
                    faceColors1: [100], faceColors2: [100], faceColors3: [-1]};
            },
        },
    };
    const locations = [[1, 5, 6, 5, 0, [7]], [1, 8, 9, 8, 0, [7]], [2, 8, 9, 0, 0, [8]]];
    const scene = {square: [0, 0], types: {1: {width: 1, length: 1, seqId: 11}, 2: {decorDisplacement: 32}},
        planes: [{locations, heights: new Int32Array(4096)}]};
    const input = {scene, level: 0, heights: new Map(), layers: new Map()};
    const [wall, front, back] = await new SdMapDataLoader().sceneryAnimations({sceneBuilder}, input,
        [{index: 0}, {index: 1}]);
    assert.deepEqual(calls, [[4, 0], [4, 4], [4, 6]]);
    assert.deepEqual([wall, front, back].map(track => track.depthLayer), [2, 2, 2]);
    assert.equal(wall.offset[0] * 128, wall.locsAnimated[0].x + 1);
    assert.deepEqual([front.locsAnimated[0].x, front.locsAnimated[0].y], [8.5 * 128 + 16, 9.5 * 128 - 16]);
    assert.deepEqual([back.locsAnimated[0].x, back.locsAnimated[0].y], [8.5 * 128, 9.5 * 128]);
    assert.notEqual(front.geometryKey, back.geometryKey);
});

test("animated contours follow the selected model while placement and packet overrides stay on the parent", async () => {
    const sceneBuilder = {
        locTypeLoader: {init() {}, load: id => ({id, models: {10: [7]}, contourGroundType: id % 2})},
        locModelLoader: {
            seqTypeLoader: {get: () => ({frameIds: [7], frameLengths: [4], frameStep: 1})},
            getModelAnimated() {
                return {verticesX: [-128, 128, 0], verticesY: [0, 0, -128], verticesZ: [0, 0, 0],
                    faceCount: 1, indices1: [0], indices2: [1], indices3: [2],
                    faceColors1: [100], faceColors2: [100], faceColors3: [-1]};
            },
        },
    };
    const heights = Int32Array.from({length: 4096}, (_, tile) => (tile >> 6) * 128);
    const locations = [[1, 4], [2, 3], [1, 3], [2, 4], [1, 1]].map(([parent, id], n) =>
        [id, 5, 2 + n, 10, 1, [7], parent, 1, 42]);
    const placed = {width: 1, length: 2, seqId: 40};
    const variant = {width: 1, length: 1, seqId: 41};
    const scene = {square: [0, 0], types: {1: placed, 2: placed, 3: variant, 4: variant},
        planes: [{locations}, {heights, renderFlags: {322: 2}}]};
    const input = {scene, level: 0, heights: new Map(), layers: new Map()};
    const ranges = locations.map((_, index) => ({index}));
    const loader = new SdMapDataLoader();
    const tracks = await loader.sceneryAnimations({sceneBuilder}, input, ranges);
    assert.deepEqual(tracks.map(t => t.groundPlane), [undefined, 1, 1, undefined, 1]);
    assert.deepEqual(tracks.map(t => t.offset[1]), [6, 0, 0, 6, 0]);
    assert.deepEqual(tracks[0].offset, [6, 6, 2.5]);
    assert.deepEqual(tracks.map(t => t.bounds.min[1]), [4.5, 3.5, 3.5, 4.5, 3.5]);
    assert.deepEqual(tracks.map(t => t.locsAnimated[0].id), [4, 3, 3, 4, 1]);
    assert.equal(tracks[0].locsAnimated[0].level, 0);
    assert.ok(tracks[0].key.startsWith("1,5,2,10,1,1,42,"));
    const residentAnimations = new Set(tracks.map(t => t.geometryKey));
    locations[0][0] = 3;
    locations[1][8] = -1;
    const changed = await loader.sceneryAnimations({sceneBuilder}, {...input, residentAnimations}, ranges);
    assert.deepEqual(changed.map(t => t.index), [0, 2, 3, 4]);
    assert.equal(changed[0].groundPlane, 1);
    assert.ok(changed[0].geometry && changed.slice(1).every(t => t.resident));
});

test("weighted animation bakes opposite slopes per placement for ordinary and instance draws", async () => {
    const {Model} = await import("../web/rs/model/Model.js");
    const {LocEntity} = await import("../web/rs/scene/entity/LocEntity.js");
    const {Scene} = await import("../web/rs/scene/Scene.js");
    const {SceneBuffer} = await import("../web/render/buffer/SceneBuffer.js");
    const {addLocEntities} = await import("../web/render/loader/SdMapDataLoader.js");
    const pose = Object.assign(new Model(), {
        verticesCount: 3, usedVertexCount: 3, faceCount: 2,
        verticesX: [-64, 64, 0], verticesY: [0, -20, -128], verticesZ: [0, 0, 32],
        indices1: [0, 0], indices2: [1, 1], indices3: [2, 2],
        faceColors1: [0, 0], faceColors2: [0, 0], faceColors3: [0, 0], faceAlphas: [0, 64],
    });
    const type = {id: 7, sizeX: 1, sizeY: 1, seqId: 42, models: {10: [8]},
        contourGroundType: 2, contourGroundParam: 80 * 256};
    const locModelLoader = new LocModelLoader({}, {
        seqTypeLoader: {get: async () => ({frameIds: [1, 1], frameLengths: [2, 3], frameStep: -1})},
    });
    locModelLoader.getModelAnimated = async (def, shape, rotation, seq, frame, contour) =>
        locModelLoader.placeModel(pose, def, contour);
    const sceneBuilder = {locModelLoader, locTypeLoader: {init() {}, load: () => type}};
    const loader = new SdMapDataLoader();
    const xs = [1, 5];
    const locations = xs.map(x => [7, x, 3, 10, 1, [8]]);
    const heights = Int32Array.from({length: 4096}, (_, i) => [128, 96, 160, 128, 128, 160, 96][i >> 6] ?? 128);
    const scene = {square: [0, 0], planes: [{locations, heights}], types: {7: {width: 1, length: 1, seqId: 42}}};
    const input = {scene, level: 0, heights: new Map(), layers: new Map()};
    const ranges = xs.map((_, index) => ({index}));
    const tracks = await loader.sceneryAnimations({sceneBuilder}, input, ranges);
    // The foot follows all 32 units, the middle follows half, the tip stays fixed.
    const expected = [[32, -36, -128], [-32, -4, -128]];
    assert.equal(tracks.length, 2);
    for (const [i, track] of tracks.entries()) {
        assert.equal(track.groundPlane, undefined);
        assert.equal(track.offset[1], 1);
        const {vertices, indices, ranges} = track.geometry;
        assert.equal(track.baseFrame, 2);
        for (const frame of ranges) for (const [offset, count] of frame) {
            const ids = indices.slice(offset / 4, offset / 4 + count);
            assert.deepEqual(Array.from(ids, j => 16384 - (vertices[3*j+1] & 32767)), expected[i]);
        }
    }
    const instance = new Scene(1, 10, 10);
    for (const [x, column] of instance.tileHeights[0].entries()) column.fill(-heights[x * 64]);
    instance.locations = xs.map(x => ({x, y: 3, level: 0, models: [new LocEntity(7, 10, 1, 0, x, 3, 42, false)]}));
    await addLocEntities(instance, sceneBuilder);
    assert.equal(instance.locAnimatedGroups.length, 2);
    for (const [i, group] of instance.locAnimatedGroups.entries()) {
        const {vertices, frames} = new SceneBuffer(new Set()).packLocFrames(instance.locAnimationGeometry, group.anim);
        for (const frame of frames) for (const [first, count] of frame) {
            assert.deepEqual(Array.from({length: count}, (_, j) => -128 * vertices[(first+j)*9+1]), expected[i]);
        }
    }
    assert.equal(pose.contourVerticesY, undefined);
});

test("instance frames preserve fractional coordinates after rotation and packing, independently of smoothing", async () => {
    const {LocEntity} = await import("../web/rs/scene/entity/LocEntity.js");
    const {Scene} = await import("../web/rs/scene/Scene.js");
    const {SceneBuffer} = await import("../web/render/buffer/SceneBuffer.js");
    const {addLocEntities} = await import("../web/render/loader/SdMapDataLoader.js");
    const mesh = ModelData.fromMesh({vertices: [1, -3, 5, 3, 0, 0, 0, 0, 3], faces: [0, 1, 2, 740]});
    mesh.vertexSkins = new Int32Array(3);
    const type = {id: 7, models: {10: [12]}};
    const loader = new LocModelLoader({getModel: () => mesh}, {
        seqTypeLoader: {get: async () => ({frameIds: [1], frameLengths: [4], frameStep: 1})},
        seqFrameLoader: {load: async () => ({types: [3], labels: [[0]], transforms: [[0, [64, 64, 64]]]})},
    });
    const builder = {locTypeLoader: {load: () => type}, locModelLoader: loader};
    const scene = new Scene(1, 10, 10);
    scene.locations = [0, 1, 2, 3].map(turn => ({x: turn, y: 3, level: 0,
        models: [new LocEntity(7, 10, turn, 0, turn, 3, 42, false)]}));
    await addLocEntities(scene, builder);
    const expected = [[0.5, 2.5], [2.5, -0.5], [-0.5, -2.5], [-2.5, 0.5]];
    assert.equal(scene.locAnimatedGroups.length, 4);
    for (const [turn, {anim}] of scene.locAnimatedGroups.entries()) {
        const {vertices, durations} = new SceneBuffer().packLocFrames(scene.locAnimationGeometry, anim);
        assert.deepEqual(durations, [80]);
        assert.deepEqual(Array.from(vertices.slice(0, 3), n => n * 128), [expected[turn][0], 1.5, expected[turn][1]]);
    }
    const ordinary = await loader.getModelAnimated(type, 10, 0, 42, 0);
    assert.deepEqual([ordinary.verticesX[0], ordinary.verticesY[0], ordinary.verticesZ[0]], [0, -1, 2]);
    assert.equal(mesh.verticesX[0], 1);
});
