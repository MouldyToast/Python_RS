import assert from "node:assert/strict";
import { test } from "node:test";
import { ProjectileManager } from "../web/render/projectiles/ProjectileManager.js";
import { ProjectileRenderer } from "../web/render/projectiles/ProjectileRenderer.js";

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

    const draws = [];
    new ProjectileRenderer({ prepare: () => ({ count: 3, opaqueEnd: 3 }) }).drawFrame(
        manager, 1041.5 * 20, {
            resolve, level: 0, baseX: 0, baseZ: 0, heightOrigin: -1.5, translucentDraws: [],
            drawPass(_shot, _model, pose, offset) { draws.push({ pose, offset }); },
        },
    );
    // Samples from TSPS 50f1ef12, including slope scaling and the packed seven-bit pitch.
    near(shots[0].currentZ, -247.15372998147646);
    near(shots[1].currentZ, -274.0140394663722);
    assert.equal(shots[0].getRotation().pitch, 1923);
    near(draws[0].pose.pitch, 1920 * 0.00306796157);
    near(draws[0].offset[1], -1.5 + 247.15372998147646 / 128);

    frame(1060);
    near(shots[0].currentZ, -331.91644013555356);
    near(shots[1].currentZ, -330.01586264409644);
    assert.equal(frame(1082).length, 1);
    assert.equal(frame(1126).length, 0);
    assert.equal(shots[1].currentZ, -236);
});
