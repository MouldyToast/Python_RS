import gameCache from "../web/game-cache.json" with { type: "json" };
import assert from "node:assert/strict";
import { test } from "node:test";
import { cacheKey, createMapSquareCache, isCacheable, shouldStore, terrainCacheKey } from "../web/game/worker/MapSquareCache.js";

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
        { hdMaterials: true },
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
    assert.equal(await cache.readSquare("square"), undefined);
    await cache.writeSquare("square", {data: {geometry: new Float32Array([1, 2, 3])}});
});

test("only ordinary cache-backed squares use the coordinate key", () => {
    assert.equal(cacheKey({square: [50, 50]}), `square:${gameCache.revision}:${gameCache.cache}:v12:50,50`);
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
        {hdMaterials: true},
        {textureSize: 128},
        {layers: new Map([[3, 0], [2, 1]])},
        {scrollingLayers: new Set([3])},
    ]) {
        assert.notEqual(key, await terrainCacheKey({...input, ...change}));
    }
});

test("scene changes bypass both source and geometry persistence", () => {
    for (const name of ["locOverrides", "locAnimationOverrides", "extraLocs"]) {
        const updates = {[name]: [{x: 3194, y: 3200, level: 0}]};
        assert.equal(isCacheable({sceneLocUpdates: updates}), false);
        assert.equal(isCacheable({locUpdates: updates}), false);
    }
    assert.equal(isCacheable({sceneLocUpdates: {extraLocs: [], locOverrides: []}}), true);
    for (const update of [{worldEntity: true}, {locSourceUpdate: {}}, {residentAnimations: new Set(["loc"])}]) {
        assert.equal(isCacheable(update), false);
    }
});

test("partial, failed and resident-only animation builds never replace complete squares", () => {
    const data = {animatedLocations: [{index: 3}, {index: 7}], sceneryTracks: [{index: 3, geometry: {}}]};
    assert.equal(shouldStore(true, data), false);
    data.sceneryTracks.push({index: 7, resident: true});
    assert.equal(shouldStore(true, data), false);
    data.sceneryTracks[1].geometry = {};
    assert.equal(shouldStore(false, data), false);
    assert.equal(shouldStore(true, data), true);
});

test("disabled storage does not prevent a square build", async () => {
    const cache = createMapSquareCache({open() { throw Error("Storage disabled"); }});
    assert.equal(await cache.readSquare("terrain"), undefined);
    await cache.writeSquare("terrain", {data: {}});
});

test("the worker awaits complete material storage and restores only matching, current results", async t => {
    const write = Promise.withResolvers();
    let entry, writes = 0;
    const request = result => {
        const req = {result};
        queueMicrotask(() => req.onsuccess());
        return req;
    };
    const db = {
        transaction() {
            const tx = {
                objectStore(name) {
                    if (name === "meshes") return {
                        get: () => request(structuredClone(entry)),
                        put(value) {
                            writes++;
                            entry = structuredClone(value);
                        },
                    };
                    return {put() {}, getAllKeys: () => request([]), count: () => request(1)};
                },
                set oncomplete(done) { write.resolve(() => done()); },
            };
            return tx;
        },
    };
    globalThis.indexedDB = {open: () => request(db)};
    globalThis.IDBKeyRange = {bound: () => ({})};
    t.after(() => {
        delete globalThis.indexedDB;
        delete globalThis.IDBKeyRange;
    });
    const {renderDataWorker} = await import("../web/game/worker/RenderDataWorker.js");
    const plane = {heights: Array(4096).fill(0), colors: Array(4096).fill(null),
        floorTextures: {}, overlays: {}, renderFlags: {}, locations: []};
    const input = {
        scene: {square: [50, 50], types: {}, planes: [plane]}, level: 0, source: {squares: ["s"]},
        heights: new Map(), scrollingLayers: new Set(), layers: new Map([[1, 0]]),
        textureSize: 1, textures: [[1, new Uint8Array([64, 32, 16, 255])]], loadedTextureIds: new Set([1]),
    };
    const load = (changes, controller = new AbortController()) =>
        renderDataWorker.load("terrain", {...input, ...changes}, controller.signal);
    const invalid = {textures: [[1, new Uint8Array()]]};
    await assert.rejects(load(invalid), /texture dimensions/);
    assert.equal(writes, 0);
    let published = false;
    const building = load().then(reply => { published = true; return reply; });
    const finish = await write.promise;
    assert.equal(published, false);
    assert.equal(entry.data.textures.length, 1);
    assert.equal(entry.data.floor, undefined);
    assert.ok(entry.data.terrainPickTileOffsets);
    assert.equal(entry.data.npcModels, undefined);
    finish();
    const built = await building;
    assert.deepEqual(built.result.textures, []);
    structuredClone(built.result, {transfer: built.transfer});
    const hit = await load({loadedTextureIds: new Set()});
    assert.deepEqual(hit.transfer, []);
    assert.deepEqual([...hit.result.textures[0][1][0]], [64, 32, 16, 255]);
    const controller = new AbortController();
    const pending = load({}, controller);
    controller.abort();
    await assert.rejects(pending, {name: "AbortError"});
    entry.reads = [[1, 5, 12]];
    await assert.rejects(load(invalid), /texture dimensions/);
    assert.equal(writes, 1);
});

test("storage write aborts during admission, quota failures remain nonfatal and blocked handles close", async t => {
    const prior = globalThis.IDBKeyRange;
    globalThis.IDBKeyRange = {bound: () => ({})};
    t.after(() => { globalThis.IDBKeyRange = prior; });
    function request(result) {
        const r = {result};
        queueMicrotask(() => r.onsuccess());
        return r;
    }
    let aborts = 0, writes = 0, blocked, closed = 0;
    const start = Promise.withResolvers();
    const db = {transaction() {
        const tx = {
            objectStore: () => ({
                put() {
                    if (++writes === 3) throw new DOMException("quota", "QuotaExceededError");
                },
                getAllKeys: () => request([]),
                count() {
                    start.resolve();
                    return request(0);
                },
            }),
            abort() {
                aborts++;
                setImmediate(() => tx.onabort?.());
            },
        };
        return tx;
    }};
    const cache = createMapSquareCache({open: () => request(db)});
    const controller = new AbortController();
    const key = cacheKey({square:[50,50]});
    const writing = cache.writeSquare(key, {}, controller.signal);
    await start.promise;
    controller.abort();
    await writing;
    assert.ok(aborts);
    await cache.writeSquare(key, {}, controller.signal);
    assert.equal(writes,2);
    await cache.writeSquare(key, {});
    assert.equal(writes,3);
    const unavailable = createMapSquareCache({open: () => (blocked = {})});
    const read = unavailable.readSquare(key);
    blocked.onblocked();
    assert.equal(await read,undefined);
    blocked.result = {close(){ closed++; }};
    blocked.onsuccess();
    assert.equal(closed,1);
});

test("old transformed animation tracks miss on restore but their static fragments remain reusable", async t => {
    const request = result => {
        const req = {result};
        queueMicrotask(() => req.onsuccess());
        return req;
    };
    const key = "completed:243:2796:v1:fixture";
    let entry = {data: {sceneryTracks: [{key: "12,1,2,10,0,0,42,,0", locsAnimated: [{id: 12}]}]}};
    const db = {transaction: () => ({
        objectStore: name => name === "meshes" ? {
            get: () => request(structuredClone(entry)),
            put: value => { entry = structuredClone(value); },
        } : {put() {}, getAllKeys: () => request([]), count: () => request(1)},
        set oncomplete(done) { queueMicrotask(done); },
    })};
    globalThis.IDBKeyRange = {bound: () => ({})};
    t.after(() => { delete globalThis.IDBKeyRange; });
    const cache = createMapSquareCache({open: () => request(db)});
    assert.deepEqual(await cache.readSquare(key), entry);
    entry.data.sceneryTracks[0].locsAnimated[0].id = 1;
    entry.resolvedContours = true; // Previous format sampled the full slope for opcode 81.
    assert.equal(await cache.readSquare(key), undefined);
    assert.deepEqual(await cache.readSquare(key, true), entry);
    const current = {data: {...entry.data, sceneryTracks: [{...entry.data.sceneryTracks[0], offset: [2, 1, 3]}]}};
    await cache.writeSquare(key, current);
    assert.deepEqual((await cache.readSquare(key)).data, current.data);
});
