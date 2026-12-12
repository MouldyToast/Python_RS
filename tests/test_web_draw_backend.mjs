import assert from "node:assert/strict";
import { test } from "node:test";
import { createDrawBackend } from "../web/render/DrawBackend.js";
import { renderGeometryPass } from "../web/render/render/frame/render2.js";

test("opaque scenery keeps vertex ranges and draw order with and without multi-draw", () => {
    const events = [];
    const gl = {
        TRIANGLES: 4,
        bindVertexArray(layout) { events.push(["bind", layout]); },
        drawArrays(mode, first, count) { events.push(["draw", mode, first, count]); },
    };
    const extension = {
        multiDrawArraysWEBGL(mode, firsts, firstOffset, counts, countOffset, draws) {
            events.push([
                "batch", mode, Array.from(firsts.slice(firstOffset, firstOffset + draws)),
                Array.from(counts.slice(countOffset, countOffset + draws)),
            ]);
        },
    };
    const ranges = [[0, 27], [27, 0], [81, 54], [162, 27]];
    renderGeometryPass(gl, createDrawBackend(gl, extension), "locations", ranges);
    assert.deepEqual(events.splice(0), [
        ["bind", "locations"], ["batch", 4, [0, 9, 18], [3, 6, 3]],
    ]);

    renderGeometryPass(gl, createDrawBackend(gl, null), "locations", ranges);
    assert.deepEqual(events.splice(0), [
        ["bind", "locations"], ["draw", 4, 0, 3], ["draw", 4, 9, 6], ["draw", 4, 18, 3],
    ]);

    const backend = createDrawBackend(gl, extension);
    backend.draw([[27, 0], [81, 27]]);
    backend.draw([[27, 0], [81, 0]]);
    assert.deepEqual(events, [["draw", 4, 9, 3]]);
});
