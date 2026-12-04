import assert from "node:assert/strict";
import { test } from "node:test";
import { createTerrainCache, terrainCacheKey } from "../web/terrain_cache.js";

test("terrain cache keys track mesh inputs and canonicalize map ordering", async () => {
    const input = {
        scene: { square: [50, 50], planes: [{ locations: [[15, 2, 3]] }] },
        level: 0,
        layers: new Map([[3, 1], [2, 0]]),
        heights: new Map([["50,51", { planes: [{ heights: [0, 2] }] }]]),
        scrollingLayers: new Set([3, 1]),
    };
    const key = await terrainCacheKey(input);
    assert.equal(key, await terrainCacheKey({
        ...input, layers: new Map([[2, 0], [3, 1]]), scrollingLayers: new Set([1, 3]),
    }));
    for (const change of [
        { level: 1 },
        { scene: { ...input.scene, planes: [{ locations: [[16, 2, 3]] }] } },
        { heights: new Map([["50,51", { planes: [{ heights: [0, 5] }] }]]) },
        { layers: new Map([[3, 0], [2, 1]]) },
        { scrollingLayers: new Set([3]) },
    ]) {
        assert.notEqual(key, await terrainCacheKey({ ...input, ...change }));
    }
});

test("terrain cache is optional when IndexedDB is unavailable", async () => {
    const cache = createTerrainCache(null);
    assert.equal(await cache.get("square"), undefined);
    await cache.put("square", { geometry: new Float32Array([1, 2, 3]) });
});
