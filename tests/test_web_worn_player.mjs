import assert from "node:assert/strict";
import test from "node:test";

import { createPlayerRenderer } from "../web/render/player/PlayerRenderer.js";
import { actorBounds } from "../web/scene.js";
import { moveActor } from "../web/scene_actor.js";

test("stationary equipment swaps preserve the actor's movement and can clear the appearance", () => {
    const tile = { x: 64, z: 64, level: 0 };
    const actor = moveActor(undefined, tile, 0, false);
    const equipped = moveActor(actor, { ...tile, equipment: "new", anim: [809] }, 1, false);
    assert.deepEqual(equipped.anim, [809]);
    assert.equal(moveActor(equipped, { ...tile, equipment: "new", anim: [809] }, 2, false), equipped);
    assert.deepEqual(moveActor(equipped, { ...tile, equipment: "new", anim: [808] }, 2, false).anim, [808]);
    assert.equal(equipped.equipment, "new");
    assert.equal(equipped.ends, actor.ends);
    assert.equal(moveActor(equipped, tile, 2, false).equipment, undefined);
});

const mesh = {
    vertices: [-32, 0, -32, 32, 0, -32, 0, 0, 32], faces: [0, 1, 2, 740],
    skins: [0, 0, 0], faceSkins: [0], faceAlphas: [0],
    materials: { 0: [1, 0, 1, 2] }, renderLayer: 7,
};

function rendererFixture(poseTexture) {
    const requests = new Map();
    const uploads = [];
    const released = [];
    const defaultPlayer = { buffer: "bootstrap" };
    const renderer = createPlayerRenderer({
        worker: {
            request(operation, { equipment }, signal) {
                assert.equal(operation, "worn-player");
                const request = Promise.withResolvers();
                requests.set(equipment, { ...request, signal });
                return request.promise;
            },
        },
        signal: new AbortController().signal,
        textureSize: 128, defaultPlayer, createBuffer: () => `mesh-${uploads.length}`,
        uploadActor: (buffer, geometry, labels) => uploads.push({ buffer, geometry, labels }),
        releaseBuffer: buffer => released.push(buffer),
        assignMaterial: () => 5, uploadMaterials() {}, scheduleDraw() {}, poseTexture,
    });
    function finish(equipment, model = mesh) {
        requests.get(equipment).resolve({ meshes: [model], textures: [[1, []]] });
        return new Promise(resolve => setImmediate(resolve));
    }
    return { renderer, defaultPlayer, requests, uploads, released, finish };
}

test("local and observed players hold the last base through rapid swaps and share the new base", async () => {
    const { renderer, defaultPlayer, requests, uploads, released, finish } = rendererFixture();
    const local = { id: 0, name: "Local" };
    const remote = { id: 1, name: "Remote" };
    const players = new Map([[1, remote]]);
    renderer.update(local, players);
    assert.equal(renderer.resolveRenderableAppearance(local), defaultPlayer);
    await finish("default");
    const unarmed = renderer.resolveRenderableAppearance(local);
    assert.equal(renderer.resolveRenderableAppearance(remote), unarmed);

    local.equipment = remote.equipment = "first";
    renderer.update(local, players);
    local.equipment = remote.equipment = "second";
    renderer.update(local, players);
    assert.equal(requests.size, 3);
    assert.equal(requests.get("first").signal.aborted, true);
    assert.equal(renderer.resolveRenderableAppearance(local), unarmed);
    assert.equal(renderer.resolveRenderableAppearance(remote), unarmed);
    await finish("first");
    assert.equal(uploads.length, 1);
    await finish("second");
    const equipped = renderer.resolveRenderableAppearance(local);
    assert.equal(renderer.resolveRenderableAppearance(remote), equipped);
    assert.equal(uploads[1].geometry[8], 5 + 7 / 8);
    assert.equal(actorBounds(uploads[1].geometry).hasAlpha, false);

    delete local.equipment;
    delete remote.equipment;
    renderer.update(local, players);
    assert.equal(renderer.resolveRenderableAppearance(local), unarmed);
    local.equipment = remote.equipment = "second";
    renderer.update(local, players);
    assert.equal(renderer.resolveRenderableAppearance(local), equipped);
    assert.equal(requests.size, 3);
    renderer.dispose();
    assert.equal(released.length, 2);
});

test("a streaming frame draws the new rest mesh, then shares a GPU or requested CPU pose", async t => {
    const pendingFrames = Promise.withResolvers();
    const requests = [];
    t.mock.method(globalThis, "fetch", url => {
        requests.push(url);
        if (url.includes("/seq/")) {
            return Promise.resolve(Response.json({ frameLengths: [10], frameIds: [7 << 16],
                frameStep: 1, maxLoops: null }));
        }
        return pendingFrames.promise;
    });
    const submittedRows = [];
    const { renderer, uploads, finish } = rendererFixture({
        preparePoses(poses) {
            submittedRows.push([...poses.values()]);
            return new Map([...poses.keys()].map(key => [key, 0]));
        },
    });
    const local = { id: 0, name: "Local", equipment: "first" };
    const remote = { id: 1, name: "Remote", equipment: "first" };
    const players = new Map([[1, remote]]);
    const draw = (now, actors = [local, remote]) => renderer.preparePoses(actors, now, true);
    renderer.update(local, players);
    await finish("first");
    const base = renderer.resolveRenderableAppearance(local);
    draw(0);
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(draw(20).get(local), base);
    assert.equal(draw(20).get(remote), base);
    assert.equal(uploads.length, 1);
    pendingFrames.resolve(Response.json({
        bases: { 10: [[2, 5], [[0], [1]]] },
        frames: { 0: [10, [[0, [0, 16, 0]], [1, [10, 0, 0]]]] },
    }));
    await new Promise(resolve => setImmediate(resolve));
    const posed = draw(40);
    assert.equal(posed.get(local), posed.get(remote));
    assert.equal(posed.get(local).buffer, base.buffer);
    assert.equal(posed.get(local).poseRow, 0);
    assert.equal(submittedRows.at(-1).length, 1);
    assert.notEqual(submittedRows.at(-1)[0][2], 0);
    assert.equal(uploads.length, 1);

    local.equipment = remote.equipment = "second";
    renderer.update(local, players);
    assert.equal(draw(60).get(local).buffer, base.buffer);
    await finish("second", { ...mesh, faceSkins: [1] });
    const posedCpu = draw(80);
    assert.equal(posedCpu.get(local), posedCpu.get(remote));
    assert.equal(posedCpu.get(local).poseRow, undefined);
    assert.equal(uploads.length, 3); // two rest meshes, one requested CPU pose
    assert.equal(actorBounds(uploads.at(-1).geometry).hasAlpha, true);
    assert.deepEqual(requests, ["/scene/player/seq/808.json", "/scene/player/frames/7.json"]);
    renderer.dispose();
});
