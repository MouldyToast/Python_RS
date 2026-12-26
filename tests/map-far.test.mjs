import test from "node:test";
import assert from "node:assert/strict";
import { compactFarGeometry, compactFarMap } from "../web/render/loader/FarMapData.js";

test("horizon compaction uses byte offsets and shares referenced vertices across alpha and opaque draws", () => {
    const vertices = Uint32Array.from({length: 12}, (_, i) => i);
    const indices = Uint32Array.of(0, 0, 0, 3, 1, 2, 2, 1, 3);
    const command = offset => ({offset, elements: 3, planeCullLevel: 2});
    const packed = compactFarGeometry(vertices, indices, [[command(24)], [command(12)]]);
    assert.deepEqual([...packed.vertices], [6,7,8,3,4,5,9,10,11]);
    assert.deepEqual([...packed.indices], [0,1,2,2,1,0]);
    assert.deepEqual(packed.ranges, [[command(0)], [command(12)]]);
    assert.throws(() => compactFarGeometry(vertices, indices, [[command(36)]]), RangeError);
    const tier = offset => ({full: [], lod: [{native: command(offset)}], ungrouped: []});
    const data = compactFarMap({terrainVertices: vertices, indices, drawRangesLod: [command(12)],
        nativeScenery: {vertices, indices}, sceneryDrawRanges: tier(24), sceneryDrawRangesAlpha: tier(12)});
    const result = structuredClone(data, {transfer: [data.terrainVertices.buffer, data.indices.buffer,
        data.nativeScenery.vertices.buffer, data.nativeScenery.indices.buffer]});
    assert.equal(result.drawRanges, result.drawRangesLod);
    assert.equal(result.sceneryDrawRanges.full, result.sceneryDrawRanges.lod);
    assert.deepEqual(result.nativeScenery.indices, packed.indices);
    assert.equal(vertices.byteLength, 48);
    assert.equal(indices.byteLength, 36);
});
