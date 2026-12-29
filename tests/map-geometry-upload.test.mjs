import assert from "node:assert/strict";
import test from "node:test";
import { MapGeometryUpload } from "../web/render/MapGeometryUpload.js";
import { WebGLMapSquare } from "../web/render/WebGLMapSquare.js";
import { applyQueuedMap, applyReadyStreamGenerationBatch, cancelPendingMapUploads, queueStreamMapData, takePreparedQueuedMap } from "../web/render/render/streaming.js";
import { queueLoadMap } from "../web/render/render/streaming2.js";
import { MapManager } from "../web/game/MapManager.js";
import { getMapSquareId } from "../web/rs/map/MapFileIndex.js";

function context() {
    const released = [], writes = [], frames = [];
    const host = {
        mapsToLoad: [], pendingStreamMapsByGeneration: new Map(), gl: {deleteTexture(texture) { released.push(texture); }, deleteBuffer(buffer) {released.push(buffer);}},
        createIndexBuffer: (_buffer, _indices, prepared) => prepared ?? {},
        createBuffer: () => ({}), releaseBuffer: buffer => released.push(buffer),
        writeBuffer(buffer, bytes, offset) { writes.push({buffer, bytes, offset}); },
        mapManager: {getGridMapIdsSnapshot: () => [], isStreamMapReady: () => false},
        scheduleDraw() {
            if (!frames.length) frames.push(() => {
                const applied = applyReadyStreamGenerationBatch(host);
                const next = takePreparedQueuedMap(host);
                return applied + Number(next ? applyQueuedMap(next) : false);
            });
        },
    };
    return {host, released, writes, frames};
}

test("large square prepares bounded chunks, transfers the buffer and hands the height texture to its replacement", () => {
    const {host, writes, released} = context();
    const storage = new ArrayBuffer(MapGeometryUpload.FRAME_BYTES + 128);
    const data = {terrainVertices: new Uint32Array(storage, 64), indices: new Uint32Array(3), floor: new Float32Array(), animatedLocations: [], heightMapTextureData: []};
    assert.equal(WebGLMapSquare.prepareLoad(host, data), false);
    assert.ok(writes.reduce((sum, w) => sum + w.bytes.byteLength, 0) <= MapGeometryUpload.FRAME_BYTES);
    while (!WebGLMapSquare.prepareLoad(host, data)) {}
    let copied = 0;
    for (const {buffer, bytes, offset} of writes.slice(0, -1)) {
        assert.equal(buffer, writes[0].buffer);
        assert.equal(offset, copied);
        assert.equal(bytes.byteOffset, 64 + offset);
        assert.ok(bytes.byteLength <= MapGeometryUpload.CHUNK_BYTES);
        copied += bytes.byteLength;
    }
    assert.equal(copied, data.terrainVertices.byteLength);
    assert.equal(writes.at(-1).bytes.buffer, data.indices.buffer);
    const original = new WebGLMapSquare(host, data, {heightMapTexture: {}, heightMapTextureData: new Int16Array(1)});
    const replacement = new WebGLMapSquare(host, {...data, terrainVertices: new Uint32Array(9), indices: new Uint32Array(3)}, original);
    assert.equal(original.indexBuffer, writes.at(-1).buffer);
    original.delete(replacement);
    WebGLMapSquare.cancelPreparedLoad(data);
    assert.deepEqual(released, [original.indexBuffer, writes[0].buffer]);
    replacement.delete();
    assert.deepEqual(released, [original.indexBuffer, writes[0].buffer, replacement.indexBuffer, replacement.terrainBuffer, original.heightMapTexture]);
});

test("cancelling a partially uploaded square releases its GPU allocation exactly once", async () => {
    const {host, frames, writes, released} = context();
    const data = {terrainVertices: new Uint32Array(MapGeometryUpload.FRAME_BYTES / 4 + 1), indices: new Uint32Array(3)};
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
    const data = {terrainVertices: new Uint32Array(MapGeometryUpload.FRAME_BYTES / 4 + 1), indices: new Uint32Array(3)};
    const queued = queueStreamMapData(host, data, () => current);
    current = false;
    frames.shift()();
    assert.equal(await queued, false);
    assert.deepEqual(writes, []);
});

test("a failed GPU write discards the partial square and the next queued square can install", async () => {
    const {host, frames, released} = context();
    const data = {terrainVertices: new Uint32Array(MapGeometryUpload.FRAME_BYTES / 4 + 1), indices: new Uint32Array(3)};
    host.writeBuffer = () => { throw new Error("GPU write failed"); };
    const failed = queueStreamMapData(host, data, () => true);
    const next = queueStreamMapData(host, {terrainVertices: new Uint32Array(9), indices: new Uint32Array(3)}, () => true, 1, () => {});
    await Promise.resolve();
    frames.shift()();
    await assert.rejects(failed, /GPU write failed/);
    assert.equal(released.length, 1);
    WebGLMapSquare.cancelPreparedLoad(data);
    assert.equal(released.length, 1);
    frames.shift()();
    assert.equal(await next, true);
});

test("indexed terrain preserves UV seams and pick faces independently of packed scenery", async () => {
    const {indexTerrain} = await import("../web/render/buffer/SceneBuffer.js");
    const vertex = (x, u=x) => [x,0,0,-123,0,0,u,0,-1];
    const a=vertex(0), b=vertex(1), c=vertex(2), seam=vertex(0,1), prop=vertex(9);
    const floor = [a,b,c,seam,c,b].flat();
    const mesh = {floor:Float32Array.from(floor), nativeScenery: {vertices: Uint32Array.from(prop)}, terrainEnd:0,
        opaqueEnd:63, animatedLocations:[{opaqueStart:54, translucentStart:0}]};
    indexTerrain(mesh);
    assert.deepEqual([...mesh.floor], floor);
    assert.deepEqual([...mesh.indices], [0,1,2,3,2,1]);
    assert.deepEqual(mesh.nativeScenery.vertices, Uint32Array.from(prop));
    assert.equal(mesh.terrainVertices.byteLength, 4 * 12);
    assert.deepEqual([...mesh.terrainVertices.slice(0,3)], [
        ((20480 << 17) | 1024) >>> 0, (122 << 15) | 16576, ((20480 << 17) | (255 << 9) | 48) >>> 0,
    ]);
    assert.deepEqual([mesh.terrainEnd,mesh.opaqueEnd,mesh.animatedLocations[0].opaqueStart], [0,63,54]);
});

test("ready maps follow grid order and installation time counts toward the 4 ms budget", async t => {
    const {host, frames} = context();
    let now = 0;
    t.mock.method(performance, "now", () => now);
    host.mapManager.getGridMapIdsSnapshot = () => [12, 10, 11];
    const installed = [];
    host.mapManager.isStreamMapReady = id => installed.includes(id);
    const jobs = [11, 10, 12].map(id => queueStreamMapData(host, {terrainVertices: new Uint32Array(9), indices: new Uint32Array(3)},
        () => true, id, () => { installed.push(id); now += 2; }));
    await Promise.resolve();
    assert.equal(frames.shift()(), 2);
    assert.deepEqual(installed, [12,10]);
    assert.equal(frames.shift()(), 1);
    assert.deepEqual(installed, [12,10,11]);
    assert.deepEqual(await Promise.all(jobs), [true,true,true]);
});

test("an unavailable first square holds neighbors before buffer allocation", async () => {
    const {host, writes, frames} = context();
    host.mapManager.getGridMapIdsSnapshot = () => [10, 11];
    const installed = [];
    const queue = (id, current = () => true, options) => queueStreamMapData(host,
        {terrainVertices: new Uint32Array(9), indices: new Uint32Array(3)}, current, id, () => installed.push(id), options);
    const neighbor = queue(11);
    const staleFirst = queue(10, () => false);
    assert.equal(frames.shift()(), 0);
    assert.equal(await staleFirst, false);
    assert.deepEqual(installed, []);
    assert.deepEqual(writes, []);
    const instance = queue(10, () => true, {instance: true});
    assert.equal(frames.shift()(), 1);
    assert.equal(await instance, true);
    assert.deepEqual(installed, [10]);
    const worldFirst = queue(10);
    frames.shift()();
    assert.deepEqual(await Promise.all([worldFirst, neighbor]), [true, true]);
    assert.deepEqual(installed, [10, 10, 11]);
});

test("a resident or known-absent first square opens the upload gate", async () => {
    const first = getMapSquareId(50, 50), neighbor = getMapSquareId(51, 50);
    for (const resident of [true, false]) {
        const {host, frames} = context();
        const map = host.mapManager = new MapManager(undefined, {});
        map.gridMapIds = [{mapId: first}, {mapId: neighbor}];
        if (resident) map.terrain.set("50,50", {});
        else map.invalidMapIds.add("50,50");
        const job = queueStreamMapData(host, {terrainVertices: new Uint32Array(9), indices: new Uint32Array(3)}, () => true, neighbor, () => {});
        assert.equal(frames.shift()(), 1);
        assert.equal(await job, true);
    }
});

test("the renderer hands worker geometry to the stream and publishes it on upload", async () => {
    const {host: uploadHost, frames} = context();
    const scene = {square: [50, 50], planes: [{locations: []}], textures: {}};
    const key = "50,50", id = getMapSquareId(50, 50);
    const map = uploadHost.mapManager = new MapManager(scene, {releaseMesh() {}});
    map.gridMapIds = [{mapId: id}];
    const heightMapTexture = {};
    map.terrain.set(key, {edge: 0, bytes: 0, heightMapTexture, heightMapTextureData: new Int16Array(1)});
    const data = {
        terrainVertices: new Uint32Array(9), indices: new Uint32Array(3), floor: new Float32Array(),
        animatedLocations: [], heightMapTextureData: new Int16Array(),
    };
    const enteredQueue = Promise.withResolvers();
    const events = [];
    const host = {
        renderer: {locMapRevisions: new Map(), onLocAnimationReady: () => events.push("animations"),
            registerMinimapData: () => events.push("minimap")},
        mapManager: map, uploadHost,
        worker: {async queueLoad(operation, input) {
            assert.equal(operation, "terrain");
            assert.deepEqual(input.scene.square, scene.square);
            events.push("worker");
            return data;
        }},
        squareBuildInput: () => ({
            scene, key, neighbors: [], level: 0, plane: scene.planes[0], edge: 0, variantKey: "build",
            locAnimationOverrides: new Map(), textureIdIndexMap: new Map(),
        }),
        getSquareNpcBundles: () => [],
        uploadMaterials: () => events.push("materials"),
        loadVisibleNpcModels: () => events.push("npcs"),
    };
    const loading = queueLoadMap(host, key, {scene, current: () => true, signal: new AbortController().signal,
        onQueued: enteredQueue.resolve});
    await enteredQueue.promise;
    assert.deepEqual(events, ["worker", "materials"]);
    assert.equal(frames.shift()(), 1);
    await loading;
    assert.deepEqual(events, ["worker", "materials", "minimap", "npcs", "animations"]);
    assert.equal(map.terrain.get(key).heightMapTexture, heightMapTexture);
});

test("a rebase can build its new first square with a retained upload holding the only slot", async () => {
    const {host, frames} = context();
    const clientState = {baseX: 3176, baseY: 3176};
    const queued = new Map([[50, Promise.withResolvers()], [51, Promise.withResolvers()]]);
    const installed = [];
    const map = host.mapManager = new MapManager(undefined, {
        clientState, parallelism: 1, signal: new AbortController().signal,
        hasTerrain: (x, z) => z === 50 && (x === 50 || x === 51),
        async readSquare(x, z) { return {square: [x, z]}; },
        installSquare(key, {square: [x, z]}, current, signal, instance, onQueued) {
            return queueStreamMapData(host, {terrainVertices: new Uint32Array(9), indices: new Uint32Array(3)}, current, getMapSquareId(x, z), () => {
                installed.push(x);
                map.addMap(key, {bytes: 0});
            }, {onQueued() {
                onQueued();
                queued.get(x).resolve(signal);
            }});
        },
        releaseMesh() {}, onDraw: host.scheduleDraw,
    });
    const update = () => map.update({x: 3254, z: 3232});
    try {
        update();
        const retained = await queued.get(50).promise;
        clientState.baseX = 3224;
        update();
        assert.equal(retained.aborted, false);
        assert.equal(frames.shift()(), 0);
        await queued.get(51).promise;
        frames.shift()();
        assert.deepEqual(installed, [51, 50]);
        assert.equal(await map.initialWindowReady, true);
    } finally {
        map.dispose();
        cancelPendingMapUploads(host);
    }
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
    const jobs = [1,2,3].map(id => queueStreamMapData(host, {terrainVertices: new Uint32Array(9), indices: new Uint32Array(3)},
        () => !stale || id !== 1, id, () => installed.push(id)));
    await Promise.resolve();
    stale = true;
    const cache = {endFrame() {}};
    frames.shift();
    render({renderer: {forceResize() {}, getPlayerRawPlane: () => 2},
        draw(_, plane) {
            assert.equal(plane, 2);
        },
        uploadHost: host, spotAnimCache: cache, groundItems: cache, playerRenderer: cache}, 0);
    assert.deepEqual(installed, [2]);
    assert.equal(frames.shift()(), 1);
    assert.deepEqual(await Promise.all(jobs), [false,true,true]);
    resetPerformancePolicyForTests();
});

test("a ready deck gets a turn after a full grid budget, in arrival order and skipping stale decks", async t => {
    const {render} = await import("../web/render/render/frame/render.js");
    const {host} = context();
    let now = 0;
    t.mock.method(performance, "now", () => now);
    const installed = [];
    const queue = (id, instance, current = () => true) => queueStreamMapData(host,
        {terrainVertices: new Uint32Array(9), indices: new Uint32Array(3)}, current, id, () => { installed.push(id); now += 5; }, {instance});
    const jobs = [queue(10, false), queue(11, false), queue(12, true, () => false), queue(14, true), queue(13, true)];
    const cache = {endFrame() {}};
    const frame = () => render({renderer: {forceResize() {}, getPlayerRawPlane: () => 0}, draw() {},
        uploadHost: host, spotAnimCache: cache, groundItems: cache, playerRenderer: cache}, now);
    frame();
    assert.deepEqual(installed, [10, 14]);
    frame();
    assert.deepEqual(installed, [10, 14, 11, 13]);
    assert.deepEqual(await Promise.all(jobs), [true, true, false, true, true]);
});

test("a stale worker result cannot upload materials or enter the publication queue", async () => {
    const scene = {square: [50, 50], planes: [{locations: []}], textures: {}};
    const key = "50,50", revisions = new Map();
    const calls = [];
    const host = {
        renderer: {locMapRevisions: revisions},
        mapManager: {terrain: new Map(), refreshGrid: () => calls.push("refresh")},
        worker: {async queueLoad() {
            revisions.set(key, 1);
            return {textures: []};
        }},
        squareBuildInput: () => ({scene, key, neighbors: [], level: 0, plane: scene.planes[0],
            edge: 0, variantKey: "build", textureIdIndexMap: new Map()}),
        getSquareNpcBundles: () => [],
        uploadMaterials: () => calls.push("materials"),
    };
    await queueLoadMap(host, key, {scene, current: () => true, signal: new AbortController().signal});
    assert.deepEqual(calls, ["refresh"]);
});

test("a rebase carries prepared work, drops out-of-grid results and cancels replaced uploads", async () => {
    const {host, released} = context();
    const id = getMapSquareId(50, 50);
    const data = () => ({terrainVertices: new Uint8Array(MapGeometryUpload.FRAME_BYTES + 4), indices: new Uint32Array(3)});
    let grid = [id, id + 1];
    Object.assign(host.mapManager, {gridRevision: 1, getGridMapIdsSnapshot: () => grid});
    const first = data();
    const submit = (id, data) => queueStreamMapData(host, data, () => true, id, () => assert.fail("stale install"));
    const visible = submit(id, first), gone = submit(id + 1, data());
    assert.equal(applyReadyStreamGenerationBatch(host), 0);
    assert.ok(WebGLMapSquare.pendingGeometry.has(first));
    grid = [id];
    host.mapManager.gridRevision++;
    const next = submit(id, data());
    assert.deepEqual(await Promise.all([gone, visible, submit(id + 1, data())]), [false, false, false]);
    assert.equal(released.length, 1);
    assert.ok(!WebGLMapSquare.pendingGeometry.has(first));
    assert.equal(host.pendingStreamMapsByGeneration.size, 1);
    cancelPendingMapUploads(host);
    assert.equal(await next, false);
    assert.equal(host.pendingStreamMapsByGeneration.size, 0);
});

test("an edit cancels partially prepared data immediately, restarting only absent completed work", async () => {
    const {scheduleLocGeometryUpdate} = await import("../web/render/render/locs.js");
    for (const resident of [true, false]) {
        const {host, released} = context();
        const calls = [];
        const renderer = {mapLoadHost: {uploadHost: host}, mapManager: host.mapManager};
        Object.assign(host.mapManager, {terrain: new Map(resident ? [["50,50", {}]] : []),
            refreshGrid: key => calls.push(["restart", key]), cancelMapLoad: key => calls.push(["release", key])});
        const data = {terrainVertices: new Uint8Array(MapGeometryUpload.FRAME_BYTES + 4), indices: new Uint32Array(3)};
        const queued = queueStreamMapData(host, data, () => true, getMapSquareId(50, 50), () => assert.fail());
        assert.equal(applyReadyStreamGenerationBatch(host), 0);
        scheduleLocGeometryUpdate(renderer, 50, 50, "door");
        clearTimeout(renderer.pendingLocReloadFlushTimer);
        assert.equal(await queued, false);
        assert.equal(released.length, 1);
        assert.equal(renderer.pendingLocReloadMaps.size, Number(resident));
        assert.deepEqual(calls, [[resident ? "release" : "restart", "50,50"]]);
        assert.equal(host.pendingStreamMapsByGeneration.size, 0);
    }
});

test("a full resident refresh owns terrain, picks, support heights and tracks only after successful allocation", () => {
    const {host, released} = context();
    Object.assign(host.gl, {createTexture: () => ({}), activeTexture() {}, bindTexture() {}, texImage3D() {}, texParameteri() {}});
    const base = {terrainVertices: new Uint32Array(9), indices: new Uint32Array(3), heightMapTextureData: new Int16Array(1),
        animatedLocations: [{}], terrainPickVertices: new Float32Array(9)};
    const square = new WebGLMapSquare(host, base);
    const manager = new MapManager(null, {});
    manager.addMap("50,50", square);
    square.sceneryStarts.set("fire", 123);
    const {terrainBuffer, indexBuffer, heightMapTexture, bytes} = square;
    const next = {...base, terrainPickVertices: new Float32Array(18), objSurfaceHeights: [new Int16Array([41])],
        sceneryTracks: [{key: "fire"}]};
    assert.throws(() => square.refreshSceneGeometry(next, () => {throw new Error("track upload");}), /track upload/);
    assert.equal(square.terrainBuffer, terrainBuffer);
    assert.equal(square.terrainPickVertices, base.terrainPickVertices);
    assert.equal(manager.terrainBytes, bytes);
    assert.ok(!released.includes(terrainBuffer) && !released.includes(heightMapTexture));
    const delta = square.refreshSceneGeometry(next, (replacement, tracks) => {
        assert.equal(replacement.sceneryStarts.get(tracks[0].key), 123);
        return 0;
    });
    manager.addMap("50,50", square, undefined, delta);
    assert.equal(manager.terrain.get("50,50"), square);
    assert.equal(manager.terrainBytes, bytes + 38);
    assert.equal(square.bytes, manager.terrainBytes);
    assert.equal(square.deleted, false);
    assert.equal(square.terrainPickVertices, next.terrainPickVertices);
    assert.equal(square.getObjSurfaceHeight(0, 0, 0), 41);
    for (const old of [terrainBuffer, indexBuffer, heightMapTexture]) {
        assert.equal(released.filter(resource => resource === old).length, 1);
    }
    square.delete();
});

test("staged scenery reserves and uploads signed bias after the packed vertices in the same buffer", () => {
    const {host, writes, released} = context();
    const vertices = new Uint32Array(3 * 180000);
    const faceBias = new Int8Array(180000).fill(-2);
    const data = {nativeScenery: {vertices, indices: Uint32Array.of(0, 1, 2), faceBias}};
    host.createBuffer = (bytes, packed, bias) => ({bytes, packed, bias});
    while (!WebGLMapSquare.prepareLoad(host, data)) {}
    const tail = writes.find(w => w.bytes.buffer === faceBias.buffer);
    assert.equal(tail.buffer, writes[0].buffer);
    assert.deepEqual(tail.buffer, {bytes: vertices.byteLength, packed: true, bias: faceBias});
    assert.equal(tail.offset, vertices.byteLength);
    assert.equal(tail.bytes[0], 254);
    WebGLMapSquare.cancelPreparedLoad(data);
    assert.equal(released.filter(b => b === tail.buffer).length, 1);
});
