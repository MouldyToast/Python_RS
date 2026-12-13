import gameCache from "../web/game-cache.json" with { type: "json" };
import assert from "node:assert/strict";
import { test } from "node:test";
import { cacheKey, createMapSquareCache, terrainCacheKey } from "../web/game/worker/MapSquareCache.js";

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
    const cache = createMapSquareCache(null);
    assert.equal(await cache.get("square"), undefined);
    await cache.put("square", { geometry: new Float32Array([1, 2, 3]) });
});

test("only ordinary cache-backed squares use the coordinate key", () => {
    assert.equal(cacheKey({square: [50, 50]}), `square:${gameCache.revision}:${gameCache.cache}:v10:50,50`);
    assert.notEqual(cacheKey({square: [50, 50]}), cacheKey({square: [50, 51]}));
    for (const input of [{url: "/scene/export.json"}, {square: [50, 50], embedTextures: true},
        {square: [50, 256]}, {square: [50, 50.5]}, {square: "50"}]) {
        assert.equal(cacheKey(input), undefined);
    }
});

test("ordinary geometry keys identify the source squares and resolved rendering inputs", async () => {
    const squares = [[50, 50], [50, 51], [51, 50]].map(square => cacheKey({square}));
    const input = {
        source: {squares, variantKey: "[100,101]"},
        scene: {smoothTerrain: false, models: {toJSON() { throw Error("models should not be serialized"); }}},
        level: 0,
        layers: new Map([[3, 1], [2, 0]]),
        scrollingLayers: new Set([3, 1]),
    };
    const key = await terrainCacheKey(input);
    assert.equal(key, await terrainCacheKey({...input, layers: new Map([[2, 0], [3, 1]]),
        scrollingLayers: new Set([1, 3])}));
    for (const change of [
        {source: {...input.source, squares: squares.slice(0, -1)}},
        {source: {...input.source, squares: [squares[0], squares[2], squares[1]]}},
        {source: {...input.source, variantKey: "[101,100]"}},
        {scene: {...input.scene, smoothTerrain: true}},
        {level: 1},
        {layers: new Map([[3, 0], [2, 1]])},
        {scrollingLayers: new Set([3])},
    ]) {
        assert.notEqual(key, await terrainCacheKey({...input, ...change}));
    }
});
