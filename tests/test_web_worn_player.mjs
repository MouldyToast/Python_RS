import assert from "node:assert/strict";
import test from "node:test";

import { createPlayerRenderer } from "../web/render/player/PlayerRenderer.js";
import { actorBounds } from "../web/scene.js";
import { moveActor } from "../web/scene_actor.js";

test("stationary equipment swaps preserve the actor's movement and can clear the appearance", () => {
    const tile = { x: 64, z: 64, level: 0 };
    const actor = moveActor(undefined, tile, 0, false);
    const equipped = moveActor(actor, { ...tile, equipment: "new" }, 1, false);
    assert.equal(equipped.equipment, "new");
    assert.equal(equipped.ends, actor.ends);
    assert.equal(moveActor(equipped, tile, 2, false).equipment, undefined);
});

test("players share one worn appearance and a late load cannot replace newer equipment", async () => {
    const signal = new AbortController().signal;
    const defaultPlayer = { buffer: "default" };
    const requests = [];
    const uploads = [];
    const released = [];
    const mesh = {
        vertices: [0, 0, 0, 128, 0, 0, 0, 0, 128], faces: [0, 1, 2, 740],
        materials: { 0: [1, 0, 1, 2] }, renderLayer: 7,
    };
    const renderer = createPlayerRenderer({
        worker: {
            request(operation, payload) {
                requests.push([operation, payload.equipment]);
                if (operation === "worn-player-animations") return Promise.resolve([]);
                const { promise, resolve } = Promise.withResolvers();
                requests.at(-1).push(resolve);
                return promise;
            },
        },
        signal, textureSize: 128, defaultPlayer, createBuffer: () => "worn",
        uploadActor: (_, geometry) => uploads.push(geometry),
        releaseBuffer: buffer => released.push(buffer),
        releaseAnimation() {}, assignMaterial: () => 5, uploadMaterials() {}, nextUpload() {},
        loadSequence() {}, forgetActor() {}, scheduleDraw() {},
    });
    const local = { equipment: "first" };
    renderer.update(local, new Map([[1, { equipment: "first" }]]));
    assert.equal(requests.length, 1);
    local.equipment = "second";
    renderer.update(local, new Map());
    assert.equal(renderer.modelFor(local), defaultPlayer);
    requests[0][2]({ meshes: [mesh], textures: [[1, []]] });
    requests[1][2]({ meshes: [mesh], textures: [[1, []]] });
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(uploads.length, 1);
    const geometry = uploads[0];
    assert.equal(geometry[8], 5 + 7 / 8);
    assert.equal(actorBounds(geometry).hasAlpha, false);
    assert.equal(renderer.modelFor(local).buffer, "worn");
    assert.deepEqual(requests[2].slice(0, 2), ["worn-player-animations", "second"]);
    renderer.update({}, new Map());
    assert.deepEqual(released, ["worn"]);
});
