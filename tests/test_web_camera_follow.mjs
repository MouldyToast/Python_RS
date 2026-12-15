import assert from "node:assert/strict";
import { test } from "node:test";
import { easeFollowFocal } from "../web/render/FollowFocal.js";
import { updateCameraFollow } from "../web/render/render/camera2.js";
import { cameraView } from "../web/camera.js";

const createState = () => ({
    followCamFocalXSub: 0, followCamFocalZSub: 0,
    followCamFocalLastClientCycle: -1, followCamFocalInitialized: false,
});
const focal = state => [state.followCamFocalXSub, state.followCamFocalZSub];
const close = (value, expected) => assert.ok(Math.abs(value - expected) < 1e-8, `${value} != ${expected}`);

// TSPS reference 7b4e860766b7f15a7c11542d6cd4631ba12e13fd:
// client/render/render/camera2.ts calls FollowFocal.easeFollowFocal with
// rendered player fine coordinates; camera eases over the directional speed change.
test("45-degree run turns ease the follow focal point across client cycles", () => {
    const state = createState();
    easeFollowFocal(state, 0, 0, 0);
    let x = 0, z = 0;
    const positions = new Map();
    for (let cycle = 1; cycle <= 112; cycle++) {
        const speed = cycle > 80 && cycle <= 88 ? 4 : 8;
        x += speed;
        if (cycle > 80) z += speed;
        easeFollowFocal(state, x, z, cycle);
        positions.set(cycle, focal(state));
    }
    // Reference values from the actual TSPS FollowFocal module.
    const prior = positions.get(80), turn = positions.get(81);
    close(prior[1], 0);
    close(turn[0] - prior[0], (644 - prior[0]) / 16);
    close(turn[1], 0.25);
    assert.ok(turn[0] - prior[0] > 7); // actor slowed to 4, camera did not abruptly halve.
    assert.ok(turn[0] < 644);
    assert.ok(positions.get(88)[1] < 32);
});

test("fractional frames, a distant teleport and stalls follow the TSPS snap rules", () => {
    const state = createState();
    assert.equal(easeFollowFocal(state, 1000, 2000, 10), 0);
    assert.equal(easeFollowFocal(state, 1016, 2032, 10.5), 0);
    assert.deepEqual(focal(state), [1000.5, 2001]);
    assert.equal(easeFollowFocal(state, 1016, 2032, 11), 1);
    assert.deepEqual(focal(state), [1000.984375, 2001.96875]);
    easeFollowFocal(state, 3000, 4000, 12);
    assert.deepEqual(focal(state), [3000, 4000]);
    assert.equal(easeFollowFocal(state, 3004, 4004, 45), 1);
    assert.deepEqual(focal(state), [3004, 4004]);
    assert.equal(easeFollowFocal(state, 1, 2, 0), 1);
    assert.deepEqual(focal(state), [1, 2]);
});

test("the actual camera follow caller uses absolute fine coordinates, not the map origin", () => {
    const state = createState();
    const orbit = {yaw: 0.7, pitch: 0.75, distance: 25};
    const initial = {x: 3200, z: 3200};
    const first = updateCameraFollow(state, orbit, initial, -1.5, 3200, 3200, 1, 0);
    assert.deepEqual(focal(state), [3200 * 128 + 64, 3200 * 128 + 64]);
    assert.deepEqual(first.matrix, cameraView(orbit, [-31.5, -0.75, -31.5], 1).matrix);

    const next = {x: 3200 + 4 / 128, z: 3200 + 4 / 128};
    const view = updateCameraFollow(state, orbit, next, -1.5, 3136, 3200, 1, 1);
    assert.deepEqual(focal(state), [3200 * 128 + 64.25, 3200 * 128 + 64.25]);
    const target = [32.5 + 0.25 / 128, -0.75, -31.5 + 0.25 / 128];
    assert.deepEqual(view.matrix, cameraView(orbit, target, 1).matrix);
    assert.deepEqual(next, {x: 3200 + 4 / 128, z: 3200 + 4 / 128});

    state.followCamFocalInitialized = false;
    state.followCamFocalLastClientCycle = -1;
    updateCameraFollow(state, orbit, next, -1.5, 3200, 3200, 1, 2);
    assert.deepEqual(focal(state), [3200 * 128 + 68, 3200 * 128 + 68]);
});

test("camera focal samples match the TSPS fixture at different render rates", () => {
    const reference = [
        [30, 1453.0275870169314, 813.0691581424859],
        [60, 1446.3639445726642, 806.4185791571244],
        [144, 1442.3629258025296, 802.4265157329281],
        [240, 1441.358405866306, 801.4246597081647],
    ];
    for (const [fps, expectedX, expectedZ] of reference) {
        const state = createState();
        for (let frame = 0; frame <= fps * 4; frame++) {
            const cycle = frame * 50 / fps;
            const corner = 4 * Math.min(Math.max(cycle - 80, 0), 8) + 8 * Math.max(cycle - 88, 0);
            const x = 8 * Math.min(cycle, 80) + corner;
            easeFollowFocal(state, Math.trunc(x), Math.trunc(corner), cycle);
        }
        close(state.followCamFocalXSub, expectedX);
        close(state.followCamFocalZSub, expectedZ);
    }
});
