import assert from "node:assert/strict";
import test from "node:test";
import {applyBodyColors} from "../web/rs/config/player/PlayerModelLoader.js";

test("merged player faces receive primary and secondary unsigned HSL substitutions in design order", () => {
    const mesh = {faces: [0, 1, 2, 6798, 3, 1, 2, 55232, 4, 1, 2, 4550, 5, 1, 2, 65535]};
    applyBodyColors(mesh, [8, 255, 255, 255, 9]);
    assert.deepEqual(mesh.faces, [0, 1, 2, 33697, 3, 1, 2, 33701, 4, 1, 2, 0, 5, 1, 2, 65535]);
});
