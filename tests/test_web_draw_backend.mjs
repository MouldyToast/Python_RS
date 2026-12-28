import assert from "node:assert/strict";
import { test } from "node:test";
import { createDrawBackend } from "../web/render/DrawBackend.js";
test("indexed multi-draw remaps filtered IDs and retains index offsets and instance counts", () => {
    const draws = [];
    let remap = [], useRemap = false, override;
    const storageRows = [];
    const gl = {
        TRIANGLES: 4,
        UNSIGNED_INT: 5125,
        TEXTURE0: 33984,
        getUniformLocation(_program, name) { return name; },
        uniform1i(name, value) {
            if (name === "u_useDrawIdRemap") useRemap = Boolean(value);
            if (name === "u_drawIdOverride") override = value;
        },
        createTexture() { return {}; },
        activeTexture() {},
        bindTexture() {},
        texParameteri() {},
        texImage2D(_target, _level, _format, _width, height) { storageRows.push(height); },
        texSubImage2D(_target, _level, _x, _y, _width, _height, _format, _type, data) {
            remap = data;
        },
        drawElementsInstanced(_mode, count, _type, offset, instances) {
            draws.push([override, count, offset, instances]);
        },
    };
    const extension = {
        multiDrawElementsInstancedWEBGL(_mode, counts, _c, _type, offsets, _o, instances, _i, count) {
            assert.equal(useRemap, true);
            for (let i = 0; i < count; i++) draws.push([remap[i], counts[i], offsets[i], instances[i]]);
        },
    };
    const commands = [
        {drawId: 7, elements: 18, offset: 32, instanceCount: 2},
        {drawId: 8, elements: 0, offset: 104, instanceCount: 1},
        {drawId: 12, elements: 6, offset: 108, instanceCount: 4},
    ];
    for (const backend of [createDrawBackend(gl, extension), createDrawBackend(gl, null)]) {
        backend.initIndexed({});
        backend.drawIndexed(commands);
        assert.deepEqual(draws.splice(0), [[7, 18, 32, 2], [12, 6, 108, 4]]);
        assert.equal(useRemap, false);
        backend.drawIndexed([commands[2]]);
        assert.deepEqual(draws.splice(0), [[12, 6, 108, 4]]);
        assert.equal(override, -1);
    }
    const backend = createDrawBackend(gl, extension);
    backend.initIndexed({});
    backend.drawIndexed(Array.from({length: 260}, (_, index) => ({...commands[0], drawId: index})));
    assert.deepEqual(storageRows, [16, 16, 32]);
    assert.equal(draws.at(-1)[0], 259);
});
