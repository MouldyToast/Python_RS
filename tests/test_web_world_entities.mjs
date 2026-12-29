import assert from "node:assert/strict";
import test from "node:test";

import { cameraView } from "../web/camera.js";
import { WorldEntity } from "../web/game/worldview/WorldEntity.js";
import { WorldEntityAnimator } from "../web/render/WorldEntityAnimator.js";
import { clearWorldEntityLocs, clearWorldEntityOverlays, loadWorldEntityScene } from "../web/render/render/worldEntity.js";
import { getWorldEntityMovement, projectDeckToWorld } from "../web/render/render/worldEntityMotion.js";
import { WorldEntityType } from "../web/rs/config/worldentitytype/WorldEntityType.js";

test("cache 2796 raft uses its signed attachment offsets and skeletal idle sequence", () => {
    const type = new WorldEntityType();
    type.decode(Buffer.from("14095b020104ffc005ffc008008009018019347018011a1c7800", "hex"));
    assert.equal(type.basePlane, 1);
    assert.equal(type.baseXOffset, -64);
    assert.equal(type.baseYOffset, -64);
    assert.equal(type.boundsWidth, 128);
    assert.equal(type.boundsHeight, 384);
    assert.equal(type.idleAnimationId, 13424);
    assert.equal(type.spriteId, 7288);
});

test("the deck draw transform places the rider at the projected root-world position", () => {
    const animator = new WorldEntityAnimator();
    const host = {worldEntityAnimator: animator};
    const view = {baseX: 6432, baseY: 32, sizeX: 8, sizeY: 8};
    const type = {baseXOffset: -64, baseYOffset: -64};
    const entity = {hasPosition: true, position: {x: 390848, z: 408768, orientation: 512}};
    animator.setMovement(1024, getWorldEntityMovement(view, entity, type));
    const originX = 3040, originZ = 3200;
    const eye = [4, 8, -6];
    const identity = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
    animator.compose({viewMatrix: identity, projectionMatrix: identity}, eye, originX, originZ, -1.5);
    const {placement} = animator.getTransform(1024);
    const deckX = 6432.5, deckZ = 33.5;
    const dx = deckX - originX, dz = deckZ - originZ;
    const projected = projectDeckToWorld(host, 1024, deckX * 128, deckZ * 128);
    assert.deepEqual(projected, {x: 390592, z: 409152});
    assert.equal(placement[0] * dx + placement[8] * dz + placement[12], projected.x / 128 - originX);
    assert.equal(placement[2] * dx + placement[10] * dz + placement[14], projected.z / 128 - originZ);
    animator.setMovement(1024, undefined);
    assert.equal(animator.getTransform(1024), undefined);
});

test("raft idle pitches around the hull centre at every camera distance", () => {
    const animator = new WorldEntityAnimator();
    animator.setMovement(1024, {x: 3053.5, z: 3193.5, centreX: 6435.5, centreZ: 35.5, cos: 0, sin: 1});
    const originX = 3040, originZ = 3200, groundY = -1.5;
    const worldCentre = [3053.5 - originX, groundY, 3193.5 - originZ];
    const deckCentre = [6435.5 - originX, groundY, 35.5 - originZ];
    const height = (matrix, [x, y, z]) => matrix[1] * x + matrix[5] * y + matrix[9] * z + matrix[13];

    for (const direction of [-1, 1]) {
        // Sequence 13424 at the extremes of its idle loop.
        const pitch = direction * Math.PI / 150;
        const cos = Math.cos(pitch), sin = Math.sin(pitch);
        const lift = direction * 5.12 / 128;
        const rootTransform = new Float32Array([1, 0, 0, 0, 0, cos, sin, 0, 0, -sin, cos, 0, 0, lift, 0, 1]);
        animator.entities.set(1024, {ready: true, rootTransform});
        for (const yaw of [0, Math.PI / 2, Math.PI]) {
            for (const distance of [5, 25, 48]) {
                const view = cameraView({yaw, pitch: 0.75, distance}, worldCentre, {width: 334, height: 334, scale: 256});
                animator.compose(view, view.ray(0, 0).eye, originX, originZ, groundY);
                const {modelView} = animator.getTransform(1024);
                const centreLift = height(modelView, deckCentre) - height(view.viewMatrix, worldCentre);
                assert.ok(Math.abs(centreLift - lift) < 0.001, `distance ${distance}, yaw ${yaw}, lift ${centreLift}`);
                if (yaw === Math.PI / 2) {
                    const bow = [deckCentre[0], groundY, deckCentre[2] + 1.5];
                    const unanimatedBow = [worldCentre[0] + 1.5, groundY, worldCentre[2]];
                    const bowLift = height(modelView, bow) - height(view.viewMatrix, unanimatedBow);
                    assert.ok(Math.abs(bowLift - centreLift) > 0.01, "the bow still pitches around the centre");
                }
            }
        }
    }
});

test("sailing keeps the server movement rate across render frames and consumes every turn", () => {
    for (const frameRate of [60, 144]) {
        const boat = new WorldEntity(1);
        boat.setPosition({x: 0, y: 0, z: 0, orientation: 0});
        let tick = 0;
        let lastX = 0, lastAngle = 0;
        for (let frame = 0; frame <= 40 * frameRate; frame++) {
            const ms = frame * 1000 / frameRate;
            if (ms >= (tick + 1) * 600 + (tick % 2 ? 40 : 0)) {
                tick++;
                boat.queuePosition({x: tick * 192, y: 0, z: 0, orientation: (tick * 128) & 2047});
            }
            const cycle = ms / 20;
            boat.interpolatePath(Math.floor(cycle), cycle % 1);
            assert.ok(boat.position.x - lastX <= Math.ceil(192 / 600 * 1000 / frameRate));
            assert.ok(((boat.position.orientation - lastAngle) & 2047) <= Math.ceil(128 / 600 * 1000 / frameRate));
            lastX = boat.position.x;
            lastAngle = boat.position.orientation;
        }
        boat.interpolatePath(2100, 0);
        assert.deepEqual(boat.position, {x: tick * 192, y: 0, z: 0, orientation: (tick * 128) & 2047});
        assert.equal(boat.pendingPathStepCount, 0);
    }
});

test("deck rebuilds keep the resident mesh until the newest worker result is published", async () => {
    const view = {id: 5, configId: 1, baseX: 6432, baseY: 32, templateChunks: [[[-1]], [[123]], [[-1]], [[-1]]]};
    const pending = [], released = [];
    const host = {osrsClient: {}, getPlayerRawPlane: () => 0, worldEntityAnimator: new WorldEntityAnimator(), worldEntityOverlays: new Map(),
        worldEntityLocs: new Map()};
    const context = {
        layers: new Map([[5, 1]]),
        workerPool: {queueLoad(kind, payload, signal) {
            assert.equal(kind, "instance-terrain");
            assert.deepEqual([...payload.loadedTextureIds], [5]);
            assert.deepEqual([payload.instance.regionX, payload.instance.regionY], [804, 4]);
            assert.equal(payload.instance.templateChunks[1][6][6], 123);
            assert.equal(payload.instance.templateChunks[1][6][7], -1);
            return new Promise(resolve => pending.push({resolve, signal}));
        }},
        sceneryVars() {},
        installSquare(key, square, current, signal, destination) {
            assert.equal(destination.entityIndex, 5);
            assert.equal(destination.mapData.get(key), square.name);
            destination.meshes.set(key, {name: square.name, delete() { released.push(square.name); }});
        },
        scheduleDraw() {},
    };
    const complete = (index, name) => pending[index].resolve({
        squares: new Map([["100,0", {hasTemplate: true, name}]]), mapData: new Map([["100,0", name]]),
    });
    const start = async now => {
        const load = loadWorldEntityScene(host, view, context, now);
        await Promise.resolve();
        await Promise.resolve();
        return {load};
    };
    const initial = await start(0);
    complete(0, "initial");
    await initial.load;
    const stale = await start(300);
    const latest = await start(600);
    assert.equal(pending[1].signal.aborted, true);
    assert.equal(host.worldEntityOverlays.get(5).meshes.get("100,0").name, "initial");
    complete(1, "stale");
    await stale.load;
    assert.deepEqual(released, []);
    complete(2, "latest");
    await latest.load;
    assert.deepEqual(released, ["initial"]);
    const departing = await start(900);
    clearWorldEntityLocs(host, 5);
    assert.equal(pending[3].signal.aborted, true);
    assert.deepEqual(released, ["initial", "latest"]);
    const replacement = loadWorldEntityScene(host, {...view, configId: 2}, context, 1200);
    await Promise.resolve();
    const overlay = host.worldEntityOverlays.get(5);
    assert.equal(overlay.meshes, undefined);
    assert.equal(overlay.sources, undefined);
    complete(4, "replacement");
    await replacement;
    complete(3, "departed");
    await departing.load;
    assert.equal(overlay.sources.get("100,0").name, "replacement");
    assert.equal(overlay.meshes.get("100,0").name, "replacement");
    clearWorldEntityOverlays(host, context);
    assert.deepEqual(released, ["initial", "latest", "replacement"]);
    assert.equal(host.worldEntityOverlays.has(5), false);
});

test("overlap compresses child height about sea level before idle and leaves movement unchanged", () => {
    const animator = new WorldEntityAnimator();
    const identity = [1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1];
    const view = {viewMatrix: identity, projectionMatrix: identity};
    const movement = {x: 3053, z: 3193, centreX: 6436, centreZ: 36, cos: 0, sin: 1};
    animator.setMovement(7, Object.freeze(movement));
    const placements = new Map([[7, {hidden: true, type: new WorldEntityType()}]]);
    const sea = -1.5;
    const compose = () => {
        animator.compose(view, [0, 8, 0], 3040, 3200, sea, placements);
        return animator.getTransform(7);
    };
    const result = compose();
    const height = y => (result.matrix[5] * (sea + y / 128) + result.matrix[13] - sea) * 128;
    assert.ok(Math.abs(height(0) - 12) < 0.001);
    assert.ok(Math.abs(height(500) - 17) < 0.001);
    assert.equal(result.sceneTintHsl, 39188);
    const rootTransform = Float32Array.from(identity);
    rootTransform[13] = 5 / 128;
    animator.entities.set(7, {ready: true, rootTransform});
    compose();
    assert.ok(Math.abs(height(500) - 22) < 0.001);
    animator.entities.clear();
    // A retired scene keeps drawing its previous hull until the new mesh arrives.
    placements.clear();
    assert.equal(compose().sceneTintHsl, 39188);
    assert.ok(Math.abs(height(500) - 17) < 0.001);
    placements.set(7, {hidden: false});
    assert.equal(compose().sceneTintHsl, undefined);
    assert.equal(height(500), 500);
    assert.equal(animator.getMovement(7), movement);
});
