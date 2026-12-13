import assert from "node:assert/strict";
import test from "node:test";
import { GameRenderer } from "../web/game/GameRenderer.js";
import { loadMinimapBlob } from "../web/game/worker/MinimapData.js";

test("requests one job per square and floor and ignores a result for a replaced square", async () => {
    const base = {}, newer = {}, floor = new Blob(["floor"]);
    let redrawn = 0;
    const jobs = [];
    const renderer = Object.create(GameRenderer.prototype);
    renderer.minimapSources = new WeakMap();
    renderer.minimapRequests = new WeakMap();
    renderer.osrsClient = {
        brightness: 0.8,
        onMinimapRender: () => redrawn++,
        workerPool: {queueMinimap(input, level, signal) {
            const job = Promise.withResolvers();
            jobs.push({input, level, signal, ...job});
            return job.promise;
        }},
    };
    const signal = new AbortController().signal;
    renderer.mapManager = {signal, terrain: new Map([["50,50", base]])};
    const input = {scene: {square: [50, 50]}};
    renderer.registerMinimapSource(base, {key: "50,50", input});
    const first = renderer.requestMinimapImage(base, 1);
    await renderer.requestMinimapImage(base, 1);
    const second = renderer.requestMinimapImage(base, 2);
    assert.deepEqual(jobs.map(job => [job.input, job.level, job.signal]), [[input, 1, signal], [input, 2, signal]]);
    jobs[0].resolve({blob: floor, brightness: 0.8});
    await first;
    assert.equal(base.minimapBlobs[1], floor);
    renderer.mapManager.terrain.set("50,50", newer);
    jobs[1].resolve({blob: floor, brightness: 0.8});
    await second;
    assert.equal(base.minimapBlobs[2], undefined);
    assert.equal(redrawn, 1);
});

test("palette invalidation redraws an instance floor and rejects the previous in-flight image", async () => {
    const renderer = Object.create(GameRenderer.prototype);
    renderer.minimapSources = new WeakMap();
    renderer.minimapRequests = new WeakMap();
    const square = {source: {size: 104}, minimapBlobs: []};
    renderer.mapManager = {signal: new AbortController().signal};
    renderer.minimapView = {maps: [square]};
    const jobs = [];
    renderer.osrsClient = {brightness: 0.8, workerPool: {queueMinimap(input, level) {
        const job = Promise.withResolvers();
        jobs.push({input, level, ...job});
        return job.promise;
    }}};
    const previous = renderer.requestMinimapImage(square, 0);
    renderer.osrsClient.brightness = 0.5;
    renderer.clearMinimapSources();
    const current = renderer.requestMinimapImage(square, 0);
    assert.equal(jobs[1].input.scene, square.source);
    const newer = new Blob(["brighter"]);
    jobs[1].resolve({blob: newer, brightness: 0.5});
    jobs[0].resolve({blob: new Blob(["stale"]), brightness: 0.8});
    await Promise.all([previous, current]);
    assert.equal(square.minimapBlobs[0], newer);
    assert.equal(square.minimapPalette[0], 0.5);
});

test("the PNG crops the scene border after rasterization", async () => {
    const pixels = new Int32Array(12 * 12).fill(0xff0000);
    for (let y = 4; y < 8; y++) pixels.fill(0x008040, y * 12 + 4, y * 12 + 8);
    const scene = {size: 3};
    const blob = await loadMinimapBlob({renderMinimap: () => pixels}, scene, 0, [], 1);
    const bytes = await blob.arrayBuffer();
    const view = new DataView(bytes);
    assert.deepEqual([view.getUint32(16), view.getUint32(20)], [4, 4]);
    const idatLength = view.getUint32(33);
    const stream = new Blob([bytes.slice(41, 41 + idatLength)]).stream().pipeThrough(new DecompressionStream("deflate"));
    const rows = new Uint8Array(await new Response(stream).arrayBuffer());
    assert.deepEqual([...rows], Array.from({length: 4}, () => [0, ...Array.from({length: 4}, () => [0, 128, 64]).flat()]).flat());
});
