import assert from "node:assert/strict";
import test from "node:test";
import { Frustum } from "../web/game/Frustum.js";
import { sceneryBatchVisibility, sceneryRangeVisible, selectSceneryRange } from "../web/render/SceneryVisibility.js";
import { filterSceneryRanges } from "../web/render/render/draw2.js";

test("TSPS draw2 batch rejection and containment preserve per-range visibility and detail", () => {
    const camera = new Frustum();
    camera.setPlanes([1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1]);
    const map = {x: 3200, z: 3200};
    const ranges = [-0.8, 0.3].map((x, i) => ({
        bounds: {min: [x,0,0], max: [x + 0.2,0.2,0.2]},
        start: i * 27, count: 27, chunk: [i * 32,32], lod: {start: 54 + 9 * i, count: 9},
    }));
    const geometry = {sceneryRanges: ranges, opaqueRanges: [[0,54]]};
    for (const [offset, x, expected] of [[0,3232,1], [2,3232,-1], [1,3232,0], [0,3257,0], [0,3258,-1]]) {
        const point = {x, y:3232};
        const batch = group => sceneryBatchVisibility(group, map, point, 25, camera, offset, 0);
        assert.equal(batch(ranges), expected);
        let checks = 0;
        const visible = range => {
            checks++;
            return sceneryRangeVisible(range, map, point, 25, b => camera.intersectsBox(b, offset, 0));
        };
        const select = range => selectSceneryRange(range, map, point, 23);
        const result = filterSceneryRanges(geometry, visible, select, batch);
        assert.equal(checks, expected === 0 ? 2 : 0);
        assert.deepEqual(result, filterSceneryRanges(geometry, visible, select));
    }
    ranges.push({});
    assert.equal(sceneryBatchVisibility(ranges, map, {x:3232,y:3232}, 25, camera, 9, 0), 0);
});
