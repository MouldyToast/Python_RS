import assert from "node:assert/strict";
import test from "node:test";
import { drawSortedActor } from "../web/render/DrawBackend.js";
import { usesNpcPriorityPass, getNpcPriorityGeometry, getPainterIndices } from "../web/render/npc/NpcPriorityPass.js";

test("the opaque tray orders by packed priority, then far-to-near as camera or actor rotates", () => {
    assert.ok(usesNpcPriorityPass(6011));
    assert.equal(usesNpcPriorityPass(3217), false);
    const vertices = new Float32Array(4 * 27);
    for (const [face, [z, band]] of [[3, 7], [1, 1], [2, 1], [9, 0]].entries()) {
        for (let i = face * 27; i < (face + 1) * 27; i += 9) {
            vertices[i + 2] = z;
            vertices[i + 8] = -1 + band / 8;
        }
    }
    const pose = getNpcPriorityGeometry(vertices, 3 * 27);
    const matrix = new Float32Array(16);
    matrix[11] = 1;
    const first = getPainterIndices(pose, matrix, 0);
    assert.deepEqual([...first], [6,7,8, 3,4,5, 0,1,2]);
    matrix[15] = 32;
    assert.equal(getPainterIndices(pose, matrix, 0), first);
    const reversed = [3,4,5, 6,7,8, 0,1,2];
    assert.deepEqual([...getPainterIndices(pose, matrix, Math.PI)], reversed);
    matrix[11] = -1;
    assert.deepEqual([...getPainterIndices(pose, matrix, 0)], reversed);
});

test("the tray writes colour then depth and restores the opaque state even if a draw fails", () => {
    for (const failAt of [0, 1, 2]) {
        const draws = [];
        let depth = true, colour = true, blend = false;
        const gl = {
            enable() { blend = true; }, disable() { blend = false; }, blendFuncSeparate() {},
            depthMask(value) { depth = value; },
            colorMask(...values) { assert.ok(values.every(v => v === values[0])); colour = values[0]; },
            drawElements(_, count) {
                draws.push([count, depth, colour, blend]);
                if (draws.length === failAt) throw Error("draw failed");
            },
        };
        if (failAt) assert.throws(() => drawSortedActor(gl, 9), /draw failed/);
        else drawSortedActor(gl, 9);
        assert.deepEqual(draws, [[9,false,true,true], [9,true,false,true]].slice(0, failAt || 2));
        assert.deepEqual([depth, colour, blend], [true,true,false]);
    }
});
