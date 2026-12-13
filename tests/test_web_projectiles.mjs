import assert from "node:assert/strict";
import { test } from "node:test";
import { ProjectileManager, resolveProjectileEndpoint } from "../web/render/projectiles/ProjectileManager.js";
import { ProjectileRenderer } from "../web/render/projectiles/ProjectileRenderer.js";
import { npcActorId } from "../web/game/ecs/NpcEcs.js";

test("deck projectiles resolve reused NPC slots per endpoint and track a rotating deck in root space", () => {
    const deck = {id: 5, baseX: 6400, baseY: 32, sizeX: 8, sizeY: 8};
    const boat = {hasPosition: true, position: {x: 3050 * 128, z: 3193 * 128, orientation: 512}};
    const host = {
        renderer: {osrsClient: {worldViewManager: {
            findWorldViewAt: x => x >= 6400 ? deck : undefined,
            getWorldView: id => id === 5 ? deck : undefined,
            getWorldEntity: () => boat,
        }}, worldEntityAnimator: {getMovement() {}}, worldEntityOverlays: new Map()},
        getNpc: id => new Map([[npcActorId(3, 5), {x: 2, z: 3, level: 1, worldViewId: 5}],
            [3, {x: 3048, z: 3193, level: 0, worldViewId: -1}]]).get(id),
        actorPosition(actor) { return actor; },
        ground: (_x, _z, _plane, viewId) => viewId === 5 ? -42 : -8,
    };
    const actor = {kind: "npc", serverId: 3};
    const source = {tileX: 3048, tileY: 3193, plane: 0, actor, worldViewId: 5};
    const target = {tileX: 6402, tileY: 35, plane: 1, actor};
    const resolve = (...args) => resolveProjectileEndpoint(host, ...args);
    assert.deepEqual(resolve(source, 0), {x: 3048 * 128 + 64, y: 3193 * 128 + 64, ground: -8, plane: 0});
    assert.deepEqual(resolve(target, 0), {x: 3050 * 128 - 64, y: 3193 * 128 + 192, ground: -42, plane: 0, worldViewId: 5});
    const manager = new ProjectileManager();
    manager.launch({source, target, projectileId: 27, startCycleOffset: 0, endCycleOffset: 50,
        slope: 16, startPos: 0, sourceHeight: 20, endHeight: 20}, 0, resolve);
    boat.position = {x: boat.position.x + 128, z: boat.position.z, orientation: 0};
    const [{projectile}] = [...manager.update(20, resolve)];
    assert.deepEqual(projectile.targetPlacement, {x: 3051 * 128 - 192, y: 3193 * 128 - 64,
        ground: -42, plane: 0, worldViewId: 5});
});

test("Dark bow follows the pinned TSPS trajectory and WebGL pitch packing", () => {
    const manager = new ProjectileManager();
    const source = { tileX: 10, tileY: 1, plane: 0 };
    const target = { tileX: 10, tileY: 8, plane: 0 };
    const resolve = ({ tileX, tileY }) => ({
        x: tileX * 128 + 64, y: tileY * 128 + 64, ground: tileY < 3 ? -80 : -112,
    });
    for (const [endCycleOffset, sourceHeight, endHeight] of [[81, 163, 146], [125, 192, 124]]) {
        manager.launch({
            projectileId: 10, source, target, sourceHeight, endHeight,
            slope: 16, startPos: 64, startCycleOffset: 41, endCycleOffset,
        }, 20_000, resolve);
    }

    const shots = [...manager.projectiles];
    const frame = (cycle) => [...manager.update(cycle * 20, resolve)];
    const near = (value, expected) => assert.ok(Math.abs(value - expected) < 1e-9, [value, expected]);
    assert.equal(frame(1040).filter(entry => entry.active).length, 0);
    frame(1041);
    assert.deepEqual(shots.map(shot => shot.getPosition()), [
        { x: 1344, y: 256, z: -243 }, { x: 1344, y: 256, z: -272 },
    ]);

    const renderer = new ProjectileRenderer({ prepare: () => ({ count: 3, opaqueEnd: 3 }) });
    function draw(cycle) {
        const draws = [];
        renderer.drawFrame(manager, cycle * 20, {
            resolve, level: 0, baseX: 0, baseZ: 0, heightOrigin: -1.5, translucentDraws: [],
            drawPass(_shot, _model, pose, offset) { draws.push({ pose, offset }); },
        });
        return draws;
    }
    // Cache 2777 model 3136 has its arrowhead at Z=-5 and tail at Z=72.
    // The draw shader computes y' = cos(pitch) * y - sin(pitch) * z.
    const tipRelativeToTail = ({ pose }) => -Math.sin(pose.pitch) * (-5 - 72) / 128;
    const [ascending] = draw(1041.5);
    // Samples from TSPS 50f1ef12, including slope scaling and the packed seven-bit pitch.
    near(shots[0].currentZ, -247.15372998147646);
    near(shots[1].currentZ, -274.0140394663722);
    assert.equal(shots[0].getRotation().pitch, 1923);
    near(ascending.pose.pitch, -1920 * 0.00306796157);
    near(ascending.offset[1], -1.5 + 247.15372998147646 / 128);
    assert.ok(tipRelativeToTail(ascending) > 0, "the rising arrow points up");

    frame(1060);
    near(shots[0].currentZ, -331.91644013555356);
    near(shots[1].currentZ, -330.01586264409644);
    const [descending] = draw(1070);
    assert.equal(shots[0].getRotation().pitch, 47);
    near(descending.pose.pitch, -32 * 0.00306796157);
    assert.ok(tipRelativeToTail(descending) < 0, "the falling arrow points down");
    assert.equal(frame(1082).length, 1);
    assert.equal(frame(1126).length, 0);
    assert.equal(shots[1].currentZ, -236);
});
