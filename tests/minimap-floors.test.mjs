import assert from "node:assert/strict";
import test from "node:test";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { registerMinimapData } from "../web/render/render/minimap.js";
import { GameRenderer } from "../web/game/GameRenderer.js";

const layer = {walls: new Uint8Array(), sprites: new Int16Array()};

test("requests one job per square and floor and ignores a result for a replaced square", async () => {
    const base = {x: 3200, z: 3200}, newer = {...base}, floor = new Uint32Array(8192);
    let redrawn = 0;
    const jobs = [];
    const renderer = Object.create(GameRenderer.prototype);
    renderer.minimapSources = new WeakMap();
    renderer.minimapRequests = new WeakMap();
    const client = renderer.osrsClient = Object.assign(new OsrsClient(), {
        brightness: 0.8,
        onMinimapRender: () => redrawn++,
        workerPool: {queueMinimap(input, level, signal) {
            const job = Promise.withResolvers();
            jobs.push({input, level, signal, ...job});
            return job.promise;
        }},
    });
    const signal = new AbortController().signal;
    renderer.mapManager = {signal, terrain: new Map([["50,50", base]])};
    const input = {scene: {square: [50, 50]}};
    renderer.registerMinimapSource(base, input);
    const first = renderer.requestMinimapFloor(50, 50, 1);
    await renderer.requestMinimapFloor(50, 50, 1);
    const second = renderer.requestMinimapFloor(50, 50, 2);
    assert.deepEqual(jobs.map(job => [job.input, job.level, job.signal]), [[input, 1, signal], [input, 2, signal]]);
    jobs[0].resolve({layer, terrain: floor, brightness: 0.8});
    await first;
    assert.equal(client.getMinimapFloor(50, 50, 1).terrain, floor);
    const revised = {...input, sceneLocUpdates: {locOverrides: []}};
    renderer.registerMinimapSource(base, revised);
    const fresh = renderer.requestMinimapFloor(50, 50, 2);
    await renderer.requestMinimapFloor(50, 50, 2);
    assert.equal(jobs.length, 3);
    assert.equal(jobs[2].input, revised);
    jobs[1].resolve({layer, terrain: floor, brightness: 0.8});
    await second;
    assert.equal(client.getMinimapFloor(50, 50, 2), undefined);
    renderer.mapManager.terrain.set("50,50", newer);
    jobs[2].resolve({layer, terrain: floor, brightness: 0.8});
    await fresh;
    assert.equal(client.getMinimapFloor(50, 50, 2), undefined);
    assert.equal(redrawn, 1);
    client.clearMinimapFloors();
});

test("palette invalidation redraws an instance floor and rejects the previous in-flight grid", async () => {
    const renderer = Object.create(GameRenderer.prototype);
    renderer.minimapSources = new WeakMap();
    renderer.minimapRequests = new WeakMap();
    const square = {x: 3200, z: 3200, source: {size: 104}};
    renderer.mapManager = {signal: new AbortController().signal};
    renderer.minimapView = {instanceMap: square};
    const jobs = [];
    const client = renderer.osrsClient = Object.assign(new OsrsClient(), {brightness: 0.8, workerPool: {queueMinimap(input, level) {
        const job = Promise.withResolvers();
        jobs.push({input, level, ...job});
        return job.promise;
    }}});
    const previous = renderer.requestMinimapFloor(50, 50, 0);
    renderer.osrsClient.brightness = 0.5;
    renderer.clearMinimapSources();
    const current = renderer.requestMinimapFloor(50, 50, 0);
    assert.equal(jobs[1].input.scene, square.source);
    const newer = new Uint32Array(21632);
    jobs[1].resolve({layer, terrain: newer, brightness: 0.5});
    jobs[0].resolve({layer, terrain: new Uint32Array(21632), brightness: 0.8});
    await Promise.all([previous, current]);
    assert.equal(client.getMinimapFloor(50, 50).terrain, newer);
    assert.equal(client.minimapFloors.size, 1);
    client.clearMinimapFloors();
});

test("floor grids survive partial loc changes and release their walls on replacement and logout", () => {
    const client = new OsrsClient();
    const released = [], requested = [];
    const renderer = client.worldRenderer = {
        minimapIcons: new Map(), osrsClient: client, widgetsOverlay: {minimap: {releaseWalls: floor => released.push(floor)}},
        requestMinimapFloor: (...args) => requested.push(args), clearMinimapSources() {},
    };
    const square = {x: 3136, z: 3264};
    const build = {minimapLayers: [layer, layer], minimapTerrain: [new Uint32Array(8192), new Uint32Array(8192)],
        minimapPalette: [client.brightness, client.brightness]};
    registerMinimapData(renderer, square, build);
    const ground = client.getMinimapFloor(49, 51);
    const middle = client.getMinimapFloor(49, 51, 1);
    assert.ok(ground && middle && ground !== middle);
    registerMinimapData(renderer, square, {minimapIcons: [[]], minimapTerrain: []});
    assert.equal(client.getMinimapFloor(49, 51), ground);
    assert.equal(client.getMinimapFloor(49, 51, 1), middle);
    assert.deepEqual(requested, []);
    registerMinimapData(renderer, square, {...build, minimapTerrain: [new Uint32Array(8192)]});
    assert.deepEqual(released, [ground]);
    assert.equal(client.getMinimapFloor(49, 51, 1), middle, "a ground-only upload keeps other floors");
    assert.equal(client.getMinimapFloor(49, 51, 2), undefined);
    assert.equal(client.getMinimapFloor(305, 51, 1), undefined);
    assert.deepEqual(requested, [[49, 51, 2]]);
    const current = client.getMinimapFloor(49, 51);
    client.clearMinimapFloors();
    assert.deepEqual(released, [ground, middle, current]);
    assert.equal(client.minimapFloors.size, 0);
});

test("bounded minimap cache retains a recently revisited floor", () => {
    const client = new OsrsClient();
    const limit = OsrsClient.MAX_MINIMAP_FLOORS;
    for (let i = 0; i < limit; i++) client.setMinimapFloor(i, 0, new Uint32Array(8192), 0, layer);
    const first = client.getMinimapFloor(0, 0);
    client.setMinimapFloor(0, 0, new Uint32Array(8192), 1, layer);
    assert.equal(client.minimapFloors.size, limit);
    assert.equal(client.getMinimapFloor(1, 0), undefined);
    assert.equal(client.getMinimapFloor(0, 0), first);
    client.clearMinimapFloors();
});

test("a pending terrain replacement keeps the current grid and cannot replace a newer floor", async () => {
    const square = {x: 3200, z: 3200}, client = new OsrsClient();
    const renderer = client.worldRenderer = Object.assign(Object.create(GameRenderer.prototype), {
        osrsClient: client, minimapRequests: new WeakMap(), minimapSources: new WeakMap(),
        mapManager: {signal: new AbortController().signal, terrain: new Map([["50,50", square]])},
    });
    renderer.registerMinimapSource(square, {scene: {}});
    const old = new Uint32Array(8192), current = new Uint32Array(8192);
    client.setMinimapFloor(50, 50, old, 0, layer);
    const job = Promise.withResolvers();
    client.workerPool = {queueMinimap: () => job.promise};
    const pending = renderer.requestMinimapFloor(50, 50, 0);
    assert.equal(client.getMinimapFloor(50, 50).terrain, old);
    client.setMinimapFloor(50, 50, current, 0, layer);
    job.resolve({terrain: new Uint32Array(8192), brightness: client.brightness, layer});
    await pending;
    assert.equal(client.getMinimapFloor(50, 50).terrain, current);
    client.clearMinimapFloors();
});

test("palette swaps keep the old floor through a live edit and cannot resurrect an evicted grid", async () => {
    const square = {x: 3200, z: 3200}, client = new OsrsClient();
    const jobs = [];
    client.workerPool = {queueMinimap() {
        const job = Promise.withResolvers();
        jobs.push(job);
        return job.promise;
    }};
    const renderer = client.worldRenderer = Object.assign(Object.create(GameRenderer.prototype), {
        osrsClient: client, minimapRequests: new WeakMap(), minimapSources: new WeakMap(),
    });
    renderer.mapManager = {signal: new AbortController().signal, terrain: new Map([["50,50",square]])};
    renderer.registerMinimapSource(square, {scene: {}});
    client.setMinimapFloor(50, 50, new Uint32Array(8192), 0, layer);
    const floor = client.getMinimapFloor(50, 50);
    client.workerPalette.redraw();
    assert.equal(client.getMinimapFloor(50, 50), floor);
    renderer.registerMinimapSource(square, {scene: {updated:true}});
    client.updateMinimapLayer(50, 50, 0, {...layer, sprites:Int16Array.of(6, 2, 5, 1, 1, 1)});
    assert.equal(client.getMinimapFloor(50, 50), floor);
    assert.equal(jobs.length, 2);
    jobs[0].resolve({layer, terrain: new Uint32Array(8192), brightness:client.brightness});
    await Promise.resolve();
    assert.equal(floor.layer.sprites[0], 6);
    client.releaseMinimapFloors(50, 50);
    jobs[1].resolve({layer, terrain: new Uint32Array(8192), brightness:client.brightness});
    await Promise.resolve();
    assert.equal(client.minimapFloors.size, 0);
    assert.equal(client.staleMinimapPalette.size, 0);
});
