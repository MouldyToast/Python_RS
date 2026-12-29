import assert from "node:assert/strict";
import test from "node:test";
import {ModelData} from "../web/rs/model/ModelData.js";
import {applyBodyColors} from "../web/rs/config/player/PlayerModelLoader.js";

test("merged player faces receive primary and secondary unsigned HSL substitutions in design order", () => {
    const model = ModelData.fromMesh({
        vertices: [0,0,0, 1,0,0, 0,1,0],
        faces: [0,1,2,6798, 0,1,2,55232, 0,1,2,4550, 0,1,2,65535],
    });
    applyBodyColors(model, [8, 255, 255, 255, 9]);
    assert.deepEqual([...model.faceColors], [33697, 33701, 0, 65535]);
});
