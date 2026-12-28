import assert from "node:assert/strict";
import test from "node:test";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { registerMinimapData } from "../web/render/render/minimap.js";
import { TextureCache } from "../web/widgets/gl/texture-cache.js";
import { GameRenderer } from "../web/game/GameRenderer.js";
import { loadMinimapBlob } from "../web/game/worker/MinimapData.js";

test("requests one job per square and floor and ignores a result for a replaced square", async () => {
    const base = {x: 3200, z: 3200}, newer = {...base}, floor = new Blob(["floor"]);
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
    const first = renderer.requestMinimapImage(50, 50, 1);
    await renderer.requestMinimapImage(50, 50, 1);
    const second = renderer.requestMinimapImage(50, 50, 2);
    assert.deepEqual(jobs.map(job => [job.input, job.level, job.signal]), [[input, 1, signal], [input, 2, signal]]);
    jobs[0].resolve({blob: floor, brightness: 0.8});
    await first;
    assert.equal(await (await fetch(client.getMinimapImageUrl(50, 50, 1))).text(), "floor");
    const revised = {...input, sceneLocUpdates: {locOverrides: []}};
    renderer.registerMinimapSource(base, revised);
    const fresh = renderer.requestMinimapImage(50, 50, 2);
    await renderer.requestMinimapImage(50, 50, 2);
    assert.equal(jobs.length, 3);
    assert.equal(jobs[2].input, revised);
    jobs[1].resolve({blob: floor, brightness: 0.8});
    await second;
    assert.equal(client.getMinimapImageUrl(50, 50, 2), undefined);
    renderer.mapManager.terrain.set("50,50", newer);
    jobs[2].resolve({blob: floor, brightness: 0.8});
    await fresh;
    assert.equal(client.getMinimapImageUrl(50, 50, 2), undefined);
    assert.equal(redrawn, 1);
    client.clearMinimapImageUrls();
});

test("palette invalidation redraws an instance floor and rejects the previous in-flight image", async () => {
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
    const previous = renderer.requestMinimapImage(50, 50, 0);
    renderer.osrsClient.brightness = 0.5;
    renderer.clearMinimapSources();
    const current = renderer.requestMinimapImage(50, 50, 0);
    assert.equal(jobs[1].input.scene, square.source);
    const newer = new Blob(["brighter"]);
    jobs[1].resolve({blob: newer, brightness: 0.5});
    jobs[0].resolve({blob: new Blob(["stale"]), brightness: 0.8});
    await Promise.all([previous, current]);
    assert.equal(await (await fetch(client.getMinimapImageUrl(50, 50))).text(), "brighter");
    assert.equal(client.minimapImageUrls.size, 1);
    client.clearMinimapImageUrls();
});

test("the PNG crops the scene border after rasterization", async () => {
    const pixels = new Int32Array(12 * 12).fill(0xff0000);
    for (let y = 4; y < 8; y++) pixels.fill(0x008040, y * 12 + 4, y * 12 + 8);
    const scene = {size: 3};
    const blob = await loadMinimapBlob({renderMinimap: () => pixels}, scene, 0, 1);
    const bytes = await blob.arrayBuffer();
    const view = new DataView(bytes);
    assert.deepEqual([view.getUint32(16), view.getUint32(20)], [4, 4]);
    const idatLength = view.getUint32(33);
    const stream = new Blob([bytes.slice(41, 41 + idatLength)]).stream().pipeThrough(new DecompressionStream("deflate"));
    const rows = new Uint8Array(await new Response(stream).arrayBuffer());
    assert.deepEqual([...rows], Array.from({length: 4}, () => [0, ...Array.from({length: 4}, () => [0, 128, 64]).flat()]).flat());
});

test("floor URLs survive partial loc changes and are revoked on replacement and logout", async () => {
    const client = new OsrsClient();
    const released = [], requested = [];
    const renderer = client.worldRenderer = {
        minimapIcons: new Map(), osrsClient: client, widgetsOverlay: {textures: {evictUrl: url => released.push(url)}},
        requestMinimapImage: (...args) => requested.push(args), clearMinimapSources() {},
    };
    const square = {x: 3136, z: 3264};
    const build = {minimapBlobs: [new Blob(["ground"]), new Blob(["middle"])],
        minimapPalette: [client.brightness, client.brightness]};
    registerMinimapData(renderer, square, build);
    const ground = client.getMinimapImageUrl(49, 51);
    const middle = client.getMinimapImageUrl(49, 51, 1);
    assert.ok(ground && middle && ground !== middle);
    registerMinimapData(renderer, square, {minimapIcons: [[]], minimapBlobs: []});
    assert.equal(client.getMinimapImageUrl(49, 51), ground);
    assert.equal(client.getMinimapImageUrl(49, 51, 1), middle);
    assert.deepEqual(requested, []);
    registerMinimapData(renderer, square, {...build, minimapBlobs: [new Blob(["new"])]});
    assert.deepEqual(released, [ground]);
    assert.equal(client.getMinimapImageUrl(49, 51, 1), middle, "a ground-only upload keeps other floors");
    assert.equal(client.getMinimapImageUrl(49, 51, 2), undefined);
    assert.equal(client.getMinimapImageUrl(305, 51, 1), undefined);
    assert.deepEqual(requested, [[49, 51, 2]]);
    const current = client.getMinimapImageUrl(49, 51);
    client.clearMinimapImageUrls();
    assert.deepEqual(released, [ground, middle, current]);
    assert.equal(client.minimapImageUrls.size, 0);
    await assert.rejects(fetch(current));
});

test("bounded minimap URL cache retains a recently revisited floor", () => {
    const client = new OsrsClient();
    const limit = OsrsClient.MAX_MINIMAP_URLS;
    for (let i = 0; i < limit; i++) client.setMinimapImageUrl(i, 0, URL.createObjectURL(new Blob()));
    const first = client.getMinimapImageUrl(0, 0);
    client.setMinimapImageUrl(0, 0, URL.createObjectURL(new Blob()), 1);
    assert.equal(client.minimapImageUrls.size, limit);
    assert.equal(client.getMinimapImageUrl(1, 0), undefined);
    assert.equal(client.getMinimapImageUrl(0, 0), first);
    client.clearMinimapImageUrls();
});

test("minimap texture loads coalesce, retry errors and ignore evicted image completions", t => {
    const images = [], deleted = [];
    const original = Object.getOwnPropertyDescriptor(globalThis, "Image");
    t.after(() => {
        if (original) Object.defineProperty(globalThis, "Image", original);
        else delete globalThis.Image;
    });
    globalThis.Image = class { constructor() { images.push(this); } };
    let redraws = 0;
    const cache = new TextureCache({gl: {deleteTexture: tex => deleted.push(tex)}, texture: img => img.src},
        {}, () => redraws++);
    assert.equal(cache.getTextureFromUrl("first"), undefined);
    assert.equal(cache.getTextureFromUrl("first"), undefined);
    assert.equal(images.length, 1);
    cache.evictUrl("first");
    images[0].onload();
    assert.equal(redraws, 0);
    cache.getTextureFromUrl("second");
    images[1].onerror();
    cache.getTextureFromUrl("second");
    images[2].onload();
    assert.equal(cache.getTextureFromUrl("second"), "second");
    assert.equal(redraws, 1);
    cache.evictUrl("second");
    assert.deepEqual(deleted, ["second"]);
    assert.equal(cache.pendingUrlLoads.size, 0);
});

test("terrain replacement keeps the previous image and walls during decode and discards a superseded bitmap", async t => {
    const original = Object.getOwnPropertyDescriptor(globalThis, "createImageBitmap");
    t.after(() => {
        if (original) Object.defineProperty(globalThis, "createImageBitmap", original);
        else delete globalThis.createImageBitmap;
    });
    const decodes = [];
    globalThis.createImageBitmap = () => {
        const job = Promise.withResolvers();
        decodes.push(job);
        return job.promise;
    };
    const square = {x: 3200, z: 3200}, client = new OsrsClient();
    const textures = new TextureCache({gl: {deleteTexture() {}}, texture: image => image.name}, {}, () => {});
    const renderer = client.worldRenderer = Object.assign(Object.create(GameRenderer.prototype), {
        osrsClient: client, minimapRequests: new WeakMap(), minimapSources: new WeakMap(),
        widgetsOverlay: {textures}, mapManager: {signal: new AbortController().signal, terrain: new Map([["50,50", square]])},
    });
    const old = URL.createObjectURL(new Blob(["old"]));
    t.after(() => client.clearMinimapImageUrls());
    const layer = id => ({walls: Uint8Array.of(1, 2, id, 12), sprites: Int16Array.of(id, 3, 4, 1, 1, 1)});
    client.setMinimapImageUrl(50, 50, old, 0, layer(1));
    textures.urlTextures.set(old, "old");
    client.workerPool = {queueMinimap: async input =>
        ({blob: new Blob(), brightness: client.brightness, layer: layer(input.sprite)})};
    async function change(sprite) {
        renderer.registerMinimapSource(square, {scene: {}, sprite});
        void renderer.requestMinimapImage(50, 50, 0);
        assert.deepEqual(client.minimapLayers.get(old), layer(1));
        assert.equal(client.getMinimapImageUrl(50, 50), old);
        assert.equal(client.getMinimapImageUrl(50, 50), old);
        await Promise.resolve();
    }
    await change(2);
    await change(3);
    assert.equal(decodes.length, 2);
    const closed = [];
    const image = name => ({name, close: () => closed.push(name)});
    decodes[1].resolve(image("current"));
    await Promise.resolve();
    decodes[0].resolve(image("stale"));
    await Promise.resolve();
    const url = client.getMinimapImageUrl(50, 50);
    assert.notEqual(url, old);
    assert.deepEqual(client.minimapLayers.get(url), layer(3));
    assert.deepEqual([...textures.urlTextures], [[url, "current"]]);
    assert.deepEqual(closed, ["current", "stale"]);
});

test("palette swaps keep the old floor through a live edit and cannot resurrect an evicted URL", async () => {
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
    const url = URL.createObjectURL(new Blob(["old"]));
    const layer = {walls: new Uint8Array(), sprites: new Int16Array()};
    client.setMinimapImageUrl(50, 50, url, 0, layer);
    client.workerPalette.redraw();
    assert.equal(client.getMinimapImageUrl(50, 50), url);
    renderer.registerMinimapSource(square, {scene: {updated:true}});
    client.updateMinimapLayer(50, 50, 0, {...layer, sprites:Int16Array.of(6, 2, 5, 1, 1, 1)});
    assert.equal(client.getMinimapImageUrl(50, 50), url);
    assert.equal(jobs.length, 2);
    jobs[0].resolve({blob: new Blob(["stale"]), brightness:client.brightness, layer});
    await Promise.resolve();
    assert.equal(client.minimapLayers.get(url).sprites[0], 6);
    client.releaseMinimapFloors(50, 50);
    jobs[1].resolve({blob: new Blob(["late"]), brightness:client.brightness, layer});
    await Promise.resolve();
    assert.equal(client.minimapImageUrls.size, 0);
    assert.equal(client.staleMinimapPalette.size, 0);
});
