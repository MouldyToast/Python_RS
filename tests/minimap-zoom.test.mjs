import assert from "node:assert/strict";
import test from "node:test";
import { GameRenderer } from "../web/game/GameRenderer.js";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { MinimapImageRenderer } from "../web/rs/map/MinimapImageRenderer.js";
import { loadMinimapBlob } from "../web/game/worker/MinimapData.js";
import { loadMinimap } from "../web/render/loader/SdMapDataLoader.js";

const wall = 0xeeeeee;
const sprite = {frameWidth: 8, frameHeight: 8, x: 0, y: 0,
    pixels: Uint8Array.from({length: 256}, (_, i) => i % 4 === 3 ? 255 : i & 255)};
const raster = new MinimapImageRenderer({load: id =>
    ({isInteractive: Number(id === 1), mapSceneId: id === 2 ? 0 : -1, sizeX: 2, sizeY: 2})}, async () => [sprite], {});
const scene = (size, minimapLocs) => ({size, square: [50, 50], planes: [{colors: [], minimapLocs}]});

test("one-pixel walls stay continuous across the full square at every zoom-out step", async () => {
    const locs = Array.from({length: 64}, (_, i) => [0, i, 31, 0, 1]);
    for (let z = 2; z <= 4; z += 0.25) {
        const pixels = await raster.renderMinimap(scene(64, locs), 0, [], z);
        const width = 64 * z, start = width * width / 2;
        assert.equal(pixels.length, width * width);
        assert.ok(pixels.subarray(start, start + width).every(c => c === wall));
        assert.equal(pixels.filter(c => c === wall).length, width);
    }
});

test("unequal tile spans preserve wall rotations, corners, diagonals and interactive colours", async () => {
    // At 2.5 px per tile the top row is 2px tall and the second column 3px wide.
    for (const [shape, rotation, expected] of [
        [0, 0, [2, 12]], [0, 1, [2, 3, 4]], [0, 2, [4, 14]], [0, 3, [12, 13, 14]],
        [2, 2, [4, 12, 13, 14]], [3, 2, [14]], [9, 0, [4, 12, 13]], [9, 1, [2, 13, 14]],
    ]) {
        const pixels = await raster.renderMinimap(scene(4, [[1, 1, 3, shape, rotation]]), 0, [], 2.5);
        assert.deepEqual([...pixels.keys()].filter(i => pixels[i] === 0xee0000), expected);
    }
});

test("fractional crops align with unpadded squares and sample cross-border sprites identically", async () => {
    const locs = [[0, 0, 0, 2, 1], [0, 63, 63, 2, 2]];
    const neighbor = {...scene(64, [[2, 63, 3, 10, 0]]), square: [49, 50]};
    const padded = scene(76, [...locs, [2, -1, 3, 10, 0]].map(([id,x,y,...rest]) =>
        [id, x + 6, y + 6, ...rest]));
    for (let z = 2; z <= 4; z += 0.25) {
        const a = await loadMinimapBlob(raster, scene(64, locs), 0, [neighbor], 0, z);
        const b = await loadMinimapBlob(raster, padded, 0, [], 6, z);
        assert.deepEqual(await a.arrayBuffer(), await b.arrayBuffer(), String(z));
    }
    const {blob} = await loadMinimap({minimapImageRenderer: raster},
        {scene: scene(104, locs), level: 0, minimapZoom: 2.25});
    const header = new DataView(await blob.arrayBuffer());
    assert.deepEqual([header.getUint32(16), header.getUint32(20)], [234, 234]);
});

test("wheel bursts, stale jobs, instance floors, cache reuse and URL eviction", async t => {
    t.mock.timers.enable({apis: ["setTimeout"]});
    const jobs = [], evicted = [];
    const client = new OsrsClient();
    const renderer = client.worldRenderer = Object.assign(Object.create(GameRenderer.prototype), {
        osrsClient: client, minimapSources: new WeakMap(), minimapRequests: new WeakMap(),
    });
    renderer.mapManager = {signal: new AbortController().signal};
    renderer.minimapView = {instanceMap: {x: 3200, z: 3200, source: scene(104, [])}};
    renderer.widgetsOverlay = {textures: {evictUrl: url => evicted.push(url)}};
    client.workerPool = {queueMinimap(input, level, signal) {
        const job = Promise.withResolvers();
        jobs.push({...job, input, level, signal});
        return job.promise;
    }};
    const base = URL.createObjectURL(new Blob(["base"]));
    client.setMinimapImageUrl(50, 50, base, 1);
    const lookup = () => client.getZoomedMinimapImageUrl(50, 50, 1, base);
    for (let i = 0; i < 8; i++) {
        client.applyMinimapWheelZoom(1);
        t.mock.timers.tick(10);
        assert.equal(lookup(), undefined);
    }
    assert.equal(jobs.length, 0);
    t.mock.timers.tick(80);
    lookup();
    lookup();
    assert.equal(jobs.length, 1);
    assert.equal(jobs[0].input.minimapZoom, 2);
    assert.equal(jobs[0].level, 1);
    client.setMinimapZoom(2.5);
    assert.ok(jobs[0].signal.aborted);
    t.mock.timers.tick(80);
    lookup();
    const result = {blob: new Blob(["zoom"]), brightness: client.brightness};
    jobs[1].resolve(result);
    jobs[0].resolve(result);
    await Promise.all(jobs.map(j => j.promise));
    const zoomed = lookup();
    assert.ok(zoomed && zoomed !== base);
    assert.equal(client.getMinimapImageUrl(50, 50, 1), base);
    client.setMinimapZoom(4);
    client.setMinimapZoom(2.5);
    assert.equal(lookup(), zoomed);
    assert.equal(jobs.length, 2);
    client.setMinimapZoom(3);
    t.mock.timers.tick(80);
    lookup();
    client.setMinimapImageUrl(50, 50, undefined, 1);
    jobs[2].resolve(result);
    await jobs[2].promise;
    assert.deepEqual(evicted, [zoomed, base]);
    assert.equal(client.minimapZoomImages.size, 0);
    await assert.rejects(fetch(zoomed));
    client.clearMinimapImageUrls();
});
