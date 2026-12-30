import assert from "node:assert/strict";
import { test } from "node:test";
import { followPitch, terrainRise } from "../web/render/CameraPitchFloor.js";
import { WebGLOsrsRenderer } from "../web/render/WebGLOsrsRenderer.js";
import { easeFollowFocal } from "../web/render/FollowFocal.js";
import { HEIGHT_MAP_SIZE as size, SCENE_BORDER_SIZE as border } from "../web/render/loader/SdMapDataLoader.js";
import { HEIGHT_MAP_LAYERS, TILE_SURFACE_PLAIN, getTileSurfaceKind } from "../web/game/scene/TileSurface.js";
import { resolveCameraFocusHeight, cameraFocusHeight, updateCameraFollow } from "../web/render/render/camera2.js";
import { playerFootprint } from "../web/game/scene/ActorFootprint.js";
import { cameraView } from "../web/camera.js";
import { computeRoofPlaneLimit } from "../web/game/roof/RoofVisibility.js";
import { cameraDistance, pitchAngle } from "../web/game/CameraViewport.js";
import { INSTANCE_SIZE } from "../web/common/instance/InstanceTypes.js";

const viewport = {width: 334, height: 334, scale: 256, zoom: 256};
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
    const orbit = {yaw: 0.7, pitch: 0.75};
    const initial = {x: 3200, z: 3200};
    const focusY = -1.5 + (75 + 8) / 128;
    const first = updateCameraFollow(state, orbit, initial, focusY, 3200, 3200, viewport, 0);
    assert.deepEqual(focal(state), [3200 * 128 + 64, 3200 * 128 + 64]);
    assert.deepEqual(first.matrix, cameraView({...orbit, distance: 1332 / 128}, [-31.5, focusY, -31.5], viewport).matrix);

    const next = {x: 3200 + 4 / 128, z: 3200 + 4 / 128};
    const view = updateCameraFollow(state, orbit, next, focusY, 3136, 3200, viewport, 1);
    assert.deepEqual(focal(state), [3200 * 128 + 64.25, 3200 * 128 + 64.25]);
    const target = [32.5 + 0.25 / 128, focusY, -31.5 + 0.25 / 128];
    assert.deepEqual(view.matrix, cameraView({...orbit, distance: 1332 / 128}, target, viewport).matrix);
    assert.deepEqual(next, {x: 3200 + 4 / 128, z: 3200 + 4 / 128});

    state.cameraPitchPressure = 583438;
    WebGLOsrsRenderer.prototype.resetFollowFocal.call(state);
    assert.equal(state.cameraPitchPressure, 0);
    updateCameraFollow(state, orbit, next, focusY, 3200, 3200, viewport, 2);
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

function terrain(heights, mapX = 0) {
    const data = new Int16Array(HEIGHT_MAP_LAYERS * size * size);
    heights.forEach((h, i) => data.fill(h / 8, i * size * size, (i + 1) * size * size));
    const square = {x: mapX * 64, z: 0, heightMapTextureData: data};
    return {square, meshes: new Map([[`${mapX},0`, square]])};
}

test("a helm switch drops the deck and actor adjustment, keeping one parent sample", () => {
    const root = terrain([0, 240, 64, 400]);
    const deck = terrain([0, 32], 2);
    const hull = {x: 192, z: 256};
    const rider = {meshes: deck.meshes, position: {x: 130, z: 3}, plane: 1, halfSize: 25};
    const focus = (plane, actor, follow) => cameraFocusHeight(root.meshes, plane, hull, actor, follow);
    for (const height of [0, 50, 75, 96]) {
        assert.equal(focus(0, rider, height), height + 40);
        assert.equal(focus(0, undefined, height), height);
        assert.equal(focus(2, rider, height), height + 104);
        assert.equal(focus(2, undefined, height), height + 64);
    }
    root.square.getTileRenderFlag = (level, x, z) => level === 1 && x === 1 && z === 2 ? 2 : 0;
    assert.equal(focus(0, rider, 75), 355);
    assert.equal(focus(3, undefined, 75), 475);
    hull.x += 128;
    assert.equal(focus(0, rider, 75), 115);
    assert.equal(focus(0, {...rider, meshes: undefined}, 75), 83);
});

test("walking uses bilinear footprint samples and resolves bridges per point across square edges", () => {
    const {meshes, square} = terrain([0, 240]);
    const data = square.heightMapTextureData;
    const sw = (border + 3) * size + border + 2;
    data[4 * size * size + sw] = TILE_SURFACE_PLAIN;
    data[sw + size + 1] = 16;
    const actor = {meshes, position: {x: 2, z: 3}, plane: 0, halfSize: 0};
    const focus = () => cameraFocusHeight(meshes, 0, undefined, actor, 75);
    assert.equal(focus(), 83 + 32);
    actor.halfSize = 25;
    assert.equal(focus(), 83 + 89 * 89 / 128);
    const next = terrain([0, 80], 1).square;
    next.getTileRenderFlag = (level, x) => level === 1 && x === 0 ? 2 : 0;
    meshes.set("1,0", next);
    actor.position.x = 63.4;
    assert.equal(focus(), 83 + 80);
    actor.halfSize = 0;
    assert.equal(focus(), 83);
});

test("instance floors use the instance origin and no map-square border", () => {
    const data = new Int16Array(HEIGHT_MAP_LAYERS * INSTANCE_SIZE ** 2);
    const instance = {x: 6400, z: 32, size: INSTANCE_SIZE, heightMapTextureData: data};
    const meshes = new Map([["instance", instance]]);
    const actor = {meshes, position: {x: 6480, z: 110}, plane: 2, halfSize: 0};
    data[(2 * INSTANCE_SIZE + 78) * INSTANCE_SIZE + 80] = 12;
    assert.equal(cameraFocusHeight(meshes, 0, undefined, actor, 50), 50 + 8 + 24);
    assert.equal(terrainRise({root: meshes, plane: 2}, 6480 * 128 + 64, 110 * 128 + 64), 72);
    actor.position.x = 6504;
    assert.equal(cameraFocusHeight(meshes, 0, undefined, actor, 50), 50 + 8);
});

test("the horizontal 500-unit snap boundary leaves vertical changes immediate", () => {
    const orbit = {yaw: 0, pitch: 0.75};
    for (const dx of [500, 501]) {
        const state = createState(), position = {x: 1, z: 1};
        updateCameraFollow(state, orbit, position, 115 / 128, 0, 0, viewport, 1);
        const view = updateCameraFollow(state, orbit, position, 75 / 128, 0, 0, viewport, 2,
            {x: 192 + dx, z: 192});
        close(state.followCamFocalXSub, 192 + (dx === 500 ? dx / 16 : dx));
        close(view.ray(0, 0).eye[1] - Math.sin(orbit.pitch) * (1332 / 128), 75 / 128);
    }
});

test("the camera keeps the appearance footprint during forced movement", () => {
    const {meshes, square} = terrain([0]);
    const sw = (border + 3) * size + border + 2;
    square.heightMapTextureData[sw + size + 1] = 16;
    const player = {level: 0, forcedMove: {end: 100}};
    const client = {worldViewManager: {}, npcTypeLoader: {load: id => id === 42 ? {size: 2} : undefined}};
    const focus = () => resolveCameraFocusHeight({client, root: meshes, player, position: {x: 2, z: 3}}, 75);
    assert.equal(playerFootprint(player, 50), 0);
    assert.equal(focus(), 83 + 89 * 89 / 128);
    player.npcTransformationId = 42;
    assert.equal(focus(), 83 + 115 * 115 / 128);
});

test("terrain changes the rendered orbit on whole cycles without moving the requested angle", () => {
    const host = createState(), orbit = {pitch: Math.PI / 8, yaw: 0};
    const data = new Int16Array(size * size * HEIGHT_MAP_LAYERS);
    const root = new Map([["50,50", {x: 3200, z: 3200, heightMapTextureData: data}]]);
    const terrain = {root, plane: 0, baseX: 3160, baseZ: 3160};
    const frame = cycle => updateCameraFollow(host, orbit, {x: 3210, z: 3210}, 0, 3200, 3200,
        viewport, cycle, undefined, terrain);
    data[(border + 14) * size + border + 14] = 80;
    frame(0);
    for (let cycle = 1; cycle <= 32; cycle++) frame(cycle);
    const view = frame(32.5);
    let pressure = 0;
    for (let i = 0; i < 32; i++) pressure += Math.trunc((784384 - pressure) / 24);
    assert.equal(host.cameraPitchPressure, pressure);
    assert.equal(view.pitch, Math.fround((pressure >> 8) * Math.fround(Math.PI / 8192)));
    assert.equal(view.distance, cameraDistance(view.pitch, 256));
    assert.ok(view.pitch > orbit.pitch);
    // At a low requested pitch a roof on the sightline cuts away until
    // the actual camera rises through 310. The player stays outside.
    const map = {getLocalTileSpan: () => 64, getRenderBaseTileX: () => 3200,
        getRenderBaseTileY: () => 3200, getTileRenderFlag: (_, x, y) => x === 9 && y === 9 ? 4 : 0};
    const playerTile = {x: 3210, y: 3210};
    const roof = pitch => computeRoofPlaneLimit({getMapForWorldTile: () => map}, 3, {
        playerRawPlane: 0, cameraTile: {x: 3208, y: 3208}, playerTile, targetTile: playerTile,
        cameraPitch: pitchAngle(pitch),
    });
    assert.equal(roof(view.pitch), 0);
    const high = frame(64);
    assert.equal(roof(high.pitch), 3);
    assert.equal(roof(orbit.pitch), 0);
    pressure = host.cameraPitchPressure;
    data.fill(0);
    frame(65);
    assert.equal(host.cameraPitchPressure, pressure + Math.trunc((262144 - pressure) / 80));
    for (let cycle = 66; cycle <= 800; cycle++) frame(cycle);
    assert.equal(frame(800).pitch, Math.fround(Math.PI / 8));
    assert.equal(orbit.pitch, Math.PI / 8);
});

test("a promoted corner across a square seam affects the 9 by 9 scan only inside scene bounds", () => {
    const {meshes} = terrain([0]);
    const {square} = terrain([0, 480], 1);
    square.getTileRenderFlag = (plane, x, z) => plane === 1 && x === 0 && z === 8 ? 2 : 0;
    meshes.set("1,0", square);
    const area = {root: meshes, plane: 0, baseX: 0, baseZ: 0};
    const rise = (x, z) => terrainRise(area, x * 128 + 64, z * 128 + 64);
    assert.equal(rise(60, 4), 480);
    assert.equal(rise(59, 4), 0);
    assert.equal(rise(60, 3), 0);
    assert.equal(rise(64, 8), 0); // promoted centre
    area.plane = 3;
    assert.equal(rise(60, 4), 0);
    meshes.delete("1,0");
    assert.equal(rise(60, 4), 0);
});

test("the pitch scan uses the centre surface and decoration thickness, not the actor footprint", () => {
    const {meshes, square} = terrain([0]);
    const data = square.heightMapTextureData;
    const sw = (border + 8) * size + border + 8;
    const area = {root: meshes, plane: 0, baseX: 0, baseZ: 0};
    const rise = () => terrainRise(area, 1088, 1088);
    data[sw + size + 1] = 16;
    assert.equal(rise(), 96); // no model, bilinear centre at 32
    data[4 * size * size + sw] = TILE_SURFACE_PLAIN;
    assert.equal(rise(), 128); // painted tile, SE to NW diagonal
    data[4 * size * size + sw] = getTileSurfaceKind(1, 1, true, true);
    assert.equal(rise(), 64); // model 2 rotates the diagonal, unlike paint
    data[4 * size * size + sw] = getTileSurfaceKind(2, 0, true, true);
    assert.equal(rise(), 64); // shaped tile with the other diagonal
    square.getLocTypeRotsAtLocal = () => [0, 22 | 64];
    square.getLocIdsAtLocal = () => [12, 107];
    area.locTypes = {load: id => id === 107 && {thickness: 5}};
    assert.equal(rise(), 59);
});

test("the relaxer replaces the terrain target and easing still uses whole cycles", () => {
    const {meshes, square} = terrain([0]);
    const area = {root: meshes, plane: 0, baseX: 0, baseZ: 0};
    const state = {followCamFocalXSub: 1088, followCamFocalZSub: 1088};
    const orbit = {pitch: 0.01, relaxed: true};
    square.heightMapTextureData[(border + 10) * size + border + 10] = 48;
    assert.equal(followPitch(state, orbit, 0, area), 0.01);
    followPitch(state, orbit, 1, area);
    assert.equal(state.cameraPitchPressure, 384 * 1024 / 24);
    const separate = {...state};
    for (let i = 0; i < 30; i++) followPitch(separate, orbit, 1, area);
    followPitch(state, orbit, 30, area);
    assert.equal(state.cameraPitchPressure, separate.cameraPitchPressure);
    square.heightMapTextureData.fill(0);
    const before = state.cameraPitchPressure;
    followPitch(state, orbit, 1, area);
    assert.equal(state.cameraPitchPressure, before - Math.trunc(before / 80));
});
