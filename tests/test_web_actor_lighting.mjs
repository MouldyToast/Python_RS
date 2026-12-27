import assert from "node:assert/strict";
import { test } from "node:test";
import { actorGeometry } from "../web/scene_geometry.js";
import { actorBounds } from "../web/scene.js";

test("actor lighting honors NPC ambient and contrast and remains stable across poses", () => {
    const rest = { vertices: [0, 0, 0, 128, 0, 0, 0, 0, 128], faces: [0, 1, 2, 740] };
    const pose = { ...rest, vertices: [0, 0, 0, 128, 0, 0, 0, 128, 0] };
    const rgb = geometry => Array.from(geometry.slice(3, 6));
    const base = actorGeometry([rest]);
    const posed = actorGeometry([pose], undefined, undefined, { restMeshes: [rest] });
    assert.deepEqual(rgb(posed), rgb(base));
    assert.notDeepEqual([...posed], [...base]);
    assert.ok(rgb(actorGeometry([rest], undefined, undefined, { ambient: 16 }))[0] > rgb(base)[0]);
    assert.ok(rgb(actorGeometry([rest], undefined, undefined, { contrast: 500 }))[0] < rgb(base)[0]);
});

test("actor render layers survive pose changes without turning opaque faces translucent", () => {
    const rest = { vertices: [0, 0, 0, 128, 0, 0, 0, 0, 128], faces: [0, 1, 2, 740],
        facePriorities: { 0: 5 } };
    const npc = actorGeometry([rest]);
    assert.equal(npc[8], -1 + 4 / 8);
    const player = { ...rest, renderLayer: 7, faceRenderLayers: { 0: 0 } };
    assert.equal(actorGeometry([player])[8], -1);
    const pose = { ...rest, faceOpacities: { 0: 127 } };
    const animated = actorGeometry([pose], undefined, undefined, {
        restMeshes: [{ ...rest, renderLayer: 7 }],
    });
    assert.equal(animated[8], -1 + 7 / 8 + 128 / 2048);
    assert.equal(actorBounds(npc).hasAlpha, false);
    assert.equal(actorBounds(animated).hasAlpha, true);
});

test("fixed NPC model priorities become face priorities when merged models differ", () => {
    const base = { vertices: [0, 0, 0, 128, 0, 0, 0, 0, 128], faces: [0, 1, 2, 740] };
    const upper = { ...base, priority: 6 };
    assert.equal(actorGeometry([upper])[8], -1);
    assert.equal(actorGeometry([base, upper])[27 + 8], -1 + 5 / 8);
});

test("ordinary NPC resize truncates posed cache coordinates before conversion to scene units", () => {
    const mesh = { vertices: [19, -19, -19, 33, 17, -33, -17, 33, 17], faces: [0, 1, 2, 740] };
    const geometry = actorGeometry([mesh], [120, 136]);
    const points = [0, 9, 18].flatMap(offset => Array.from(geometry.slice(offset, offset + 3), v => v * 128));
    assert.deepEqual(points, [17, 20, -17, 30, -18, -30, -15, -35, 15]);

    const fractional = { ...mesh, vertices: mesh.vertices.map(v => v + 0.5) };
    assert.equal(actorGeometry([fractional])[0] * 128, 19.5);
});

test("NPC cache priorities retain their ordering through all twelve bands on bind and posed geometry", () => {
    const mesh = {vertices: [0, 0, 0, 128, 0, 0, 0, 128, 0],
        faces: Array.from({length: 12}, () => [0, 1, 2, 740]).flat(),
        facePriorities: Array.from({length: 12}, (_, face) => face)};
    const expected = [0, 1, 2, 3, 4, 4, 5, 5, 6, 6, 7, 7];
    for (const pose of [mesh, {...mesh, vertices: mesh.vertices.map(v => v + 1)}]) {
        const draw = actorGeometry([pose], undefined, undefined, {restMeshes: [mesh]});
        assert.deepEqual(expected.map((_, i) => (draw[27 * i + 8] + 1) * 8), expected);
    }
});

test("nearby cache priorities get separate bands for NPCs and spot animations", () => {
    const mesh = {vertices: [0,0,0, 128,0,0, 0,0,128], faces: [0,1,2,740, 0,1,2,740],
        facePriorities: Int8Array.of(4, 5)};
    const geometry = actorGeometry([mesh]);
    assert.deepEqual([geometry[8], geometry[35]], [-1 + 4/8, -1 + 5/8]);
});

test("top-layer equipment decals remain opaque and torso trim stays below the cape", async () => {
    const {PlayerModelLoader} = await import("../web/rs/config/player/PlayerModelLoader.js");
    const {ModelData} = await import("../web/rs/model/ModelData.js");
    const models = {getModel: () => ModelData.fromMesh({
        vertices: [0,0,0, 128,0,0, 0,0,128], faces: Array(5).fill([0,1,2,740]).flat(),
        facePriorities: [1, 4, 5, 6, 7],
    })};
    const items = {load: slot => ({wearPos: slot, maleModel: slot, resizeX: 128, resizeY: 128, resizeZ: 128})};
    const loader = new PlayerModelLoader({ids: () => []}, models, items);
    const mesh = await loader.buildStaticModelFromEquipment("0,1,-1,-1,4~0~-1");
    assert.deepEqual([...mesh.faceRenderLayers], [7,7,7,7,7, 0,5,6,6,7, 0,1,2,2,3]);
    assert.deepEqual([...mesh.faceDecalRanks], [0,1,2,3,3, 0,0,0,0,0, 0,0,0,0,0]);
    const geometry = actorGeometry([mesh]);
    assert.equal(actorBounds(geometry, true).hasAlpha, false);
    assert.equal(geometry[3 * 27 + 8], -1 + 7 / 8 + 3 / 2048);
    const posed = {...mesh, faceOpacities: {3: 127}};
    const animated = actorGeometry([posed], undefined, undefined, {restMeshes: [mesh]});
    assert.equal(animated[3 * 27 + 8], -1 + 7 / 8 + 128 / 2048);
    assert.equal(actorBounds(animated, true).hasAlpha, true);
});

test("the fishing cape effect lifts only its water faces before animation", async () => {
    const {GfxCache} = await import("../web/render/gfx/GfxCache.js");
    const {ModelData} = await import("../web/rs/model/ModelData.js");
    const cache = new GfxCache({
        getSpotAnimTypeLoader: () => ({get: () => ({modelId: 5, widthScale: 128, heightScale: 128})}),
        getModelLoader: () => ({getModel: () => ModelData.fromMesh({
            vertices: [0,0,0, 128,0,0, 0,0,128, 0,-128,0], faces: [0,1,2,740, 0,1,3,740], facePriorities: [0,3],
        })}),
        getSeqTypeLoader: () => ({get: () => undefined}),
        getSeqFrameLoader() {}, getSkeletalSeqLoader() {},
    });
    assert.deepEqual([...(await cache.load(819)).rest.faceRenderLayers], [1, 3]);
    assert.equal((await cache.load(818)).rest.faceRenderLayers, undefined);
});
