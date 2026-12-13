import assert from "node:assert/strict";
import test from "node:test";
import { MapGeometryUpload } from "../web/render/MapGeometryUpload.js";
import { WebGLMapSquare } from "../web/render/WebGLMapSquare.js";
import { applyReadyStreamGenerationBatch, cancelPendingMapUploads, queueStreamMapData } from "../web/render/render/streaming.js";

function context() {
    const released = [], writes = [], frames = [];
    const host = {
        mapsToLoad: [], gl: {deleteTexture(texture) { released.push(texture); }},
        createBuffer: () => ({}), releaseBuffer: buffer => released.push(buffer),
        writeBuffer(buffer, bytes, offset) { writes.push({buffer, bytes, offset}); },
        mapManager: {getGridMapIdsSnapshot: () => []},
        scheduleDraw() {
            if (!frames.length) frames.push(() => applyReadyStreamGenerationBatch(host));
        },
    };
    return {host, released, writes, frames};
}

test("large square prepares bounded chunks, transfers the buffer and hands the height texture to its replacement", () => {
    const {host, writes, released} = context();
    const storage = new ArrayBuffer(MapGeometryUpload.FRAME_BYTES + 128);
    const data = {geometry: new Float32Array(storage, 64), floor: new Float32Array(), animatedLocations: [], heightMapTextureData: []};
    assert.equal(WebGLMapSquare.prepareLoad(host, data), false);
    assert.ok(writes.reduce((sum, w) => sum + w.bytes.byteLength, 0) <= MapGeometryUpload.FRAME_BYTES);
    while (!WebGLMapSquare.prepareLoad(host, data)) {}
    let copied = 0;
    for (const {buffer, bytes, offset} of writes) {
        assert.equal(buffer, writes[0].buffer);
        assert.equal(offset, copied);
        assert.equal(bytes.byteOffset, 64 + offset);
        assert.ok(bytes.byteLength <= MapGeometryUpload.CHUNK_BYTES);
        copied += bytes.byteLength;
    }
    assert.equal(copied, data.geometry.byteLength);
    const original = new WebGLMapSquare(host, data, {heightMapTexture: {}, heightMapTextureData: new Int16Array(1)});
    const replacement = new WebGLMapSquare(host, {...data, geometry: new Float32Array(9)}, original);
    original.delete(replacement);
    WebGLMapSquare.cancelPreparedLoad(data);
    assert.deepEqual(released, [writes[0].buffer]);
    replacement.delete();
    assert.deepEqual(released, [writes[0].buffer, replacement.buffer, original.heightMapTexture]);
});

test("cancelling a partially uploaded square releases its GPU allocation exactly once", async () => {
    const {host, frames, writes, released} = context();
    const data = {geometry: new Float32Array(MapGeometryUpload.FRAME_BYTES / 4 + 1)};
    const queued = queueStreamMapData(host, data, () => true);
    await Promise.resolve();
    frames.shift()();
    await Promise.resolve();
    assert.ok(writes.length);
    cancelPendingMapUploads(host);
    assert.ok(!await queued);
    WebGLMapSquare.cancelPreparedLoad(data);
    frames.shift()();
    assert.deepEqual(released, [writes[0].buffer]);
});

test("a superseded queued neighbor never allocates a buffer", async () => {
    const {host, frames, writes} = context();
    let current = true;
    const data = {geometry: new Float32Array(MapGeometryUpload.FRAME_BYTES / 4 + 1)};
    const queued = queueStreamMapData(host, data, () => current);
    current = false;
    frames.shift()();
    assert.equal(await queued, false);
    assert.deepEqual(writes, []);
});

test("a failed GPU write discards the partial square and the next queued square can install", async () => {
    const {host, frames, released} = context();
    const data = {geometry: new Float32Array(MapGeometryUpload.FRAME_BYTES / 4 + 1)};
    host.writeBuffer = () => { throw new Error("GPU write failed"); };
    const failed = queueStreamMapData(host, data, () => true);
    const next = queueStreamMapData(host, {geometry: new Float32Array(9)}, () => true, 1, () => {});
    await Promise.resolve();
    frames.shift()();
    await assert.rejects(failed, /GPU write failed/);
    assert.equal(released.length, 1);
    WebGLMapSquare.cancelPreparedLoad(data);
    assert.equal(released.length, 1);
    frames.shift()();
    assert.equal(await next, true);
});

test("indexed terrain preserves UV seams, expanded pick faces and writable scenery offsets", async () => {
    const {indexTerrain} = await import("../web/render/buffer/SceneBuffer.js");
    const vertex = (x, u=x) => [x,0,0,-123,0,0,u,0,-1];
    const a=vertex(0), b=vertex(1), c=vertex(2), seam=vertex(0,1), prop=vertex(9);
    const floor = [a,b,c,seam,c,b].flat();
    const mesh = {geometry:Float32Array.from([...floor,...prop]), terrainEnd:54,
        opaqueEnd:63, animatedLocations:[{opaqueStart:54, translucentStart:0}]};
    indexTerrain(mesh);
    assert.deepEqual([...mesh.floor], floor);
    assert.deepEqual([...mesh.indices], [0,1,2,3,2,1]);
    assert.deepEqual([...mesh.geometry], prop);
    assert.equal(mesh.terrainVertices.byteLength, 4 * 12);
    assert.deepEqual([...mesh.terrainVertices.slice(0,3)], [
        ((20480 << 17) | 1024) >>> 0, (122 << 15) | 16576, ((20480 << 17) | (255 << 9) | 48) >>> 0,
    ]);
    assert.deepEqual([mesh.terrainEnd,mesh.opaqueEnd,mesh.animatedLocations[0].opaqueStart], [0,9,0]);
});

test("ready maps follow grid order and installation time counts toward the 4 ms budget", async t => {
    const {host, frames} = context();
    let now = 0;
    t.mock.method(performance, "now", () => now);
    host.mapManager.getGridMapIdsSnapshot = () => [12, 10, 11];
    const installed = [];
    const jobs = [11, 10, 12].map(id => queueStreamMapData(host, {geometry: new Float32Array(9)},
        () => true, id, () => { installed.push(id); now += 2; }));
    await Promise.resolve();
    assert.equal(frames.shift()(), 2);
    assert.deepEqual(installed, [12,10]);
    assert.equal(frames.shift()(), 1);
    assert.deepEqual(installed, [12,10,11]);
    assert.deepEqual(await Promise.all(jobs), [true,true,true]);
});

test("held frames skip stale data and respect the single-square policy", async () => {
    const {render} = await import("../web/render/render/frame/render.js");
    const {host, frames} = context();
    const { ConfigManager } = await import("../web/runelite/client/config/ConfigManager.js");
    const { PerformanceConfig, PerformanceMode } = await import("../web/game/performance/PerformanceConfig.js");
    const { initPerformancePolicy, resetPerformancePolicyForTests } = await import("../web/game/performance/PerformancePolicy.js");
    const config = new ConfigManager();
    config.setConfigValue(PerformanceConfig, "mode", PerformanceMode.LOW);
    initPerformancePolicy(config);
    const installed = [];
    let stale = false;
    const jobs = [1,2,3].map(id => queueStreamMapData(host, {geometry: new Float32Array(9)},
        () => !stale || id !== 1, id, () => installed.push(id)));
    await Promise.resolve();
    stale = true;
    const cache = {endFrame() {}};
    frames.shift();
    render({renderer: {forceResize() {}}, draw: () => ({nextSceneryFrame: Infinity}),
        uploadHost: host, spotAnimCache: cache, groundItems: cache, playerRenderer: cache}, 0);
    assert.deepEqual(installed, [2]);
    assert.equal(frames.shift()(), 1);
    assert.deepEqual(await Promise.all(jobs), [false,true,true]);
    resetPerformancePolicyForTests();
});
