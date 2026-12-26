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

import { sceneryBuildOptions, syncSceneryDetail } from "../web/render/SceneryPolicy.js";
import { MapManager } from "../web/game/MapManager.js";
import { ClientPluginManager } from "../web/game/plugins/ClientPluginManager.js";

test("axis distance is strict for the minimum, configured threshold and extra downgrade square", () => {
    const client = {clientPlugins: new ClientPluginManager(), clientState: {}, renderer: {}};
    const far = (margin = 0) => sceneryBuildOptions(client, 50, 50, margin).farOnly;
    const player = {x: 3000, z: 3000};
    client.renderer.localPlayer = player;
    assert.equal(far(), false);
    const settings = {detailDistance: 10};
    client.clientPlugins.add({scenerySettings: () => settings});
    for (const detail of [10, 64]) {
        settings.detailDistance = detail;
        for (const margin of [0, 64]) {
            const limit = Math.max(96, detail + 64) + margin;
            for (const delta of [-0.5, 0, 0.5]) {
                player.x = 3200 - limit - delta;
                player.z = 3264 + limit + delta;
                assert.equal(far(margin), delta > 0);
            }
        }
    }
    for (const change of [{worldViewId: 0}, {onWorldEntity: true}]) {
        client.renderer.localPlayer = {...player, ...change};
        assert.equal(far(), false);
    }
    client.renderer.localPlayer = undefined;
    assert.equal(far(), false);
    client.renderer.localPlayer = player;
    client.clientState.inInstance = true;
    assert.equal(far(), false);
});

test("scan prioritises approach, prunes forgotten ids, suppresses churn and attempts at most one per turn", () => {
    const attempts = [];
    const manager = new MapManager(null, {completedSquares: true, client: {clientPlugins: {scenerySettings: () => ({})}}});
    const renderer = {mapManager: manager};
    manager.windowKey = "50,50";
    manager.streamOrder = ["46,50", "49,50", "47,50"].map((key, mapId) => ({key, mapId}));
    manager.gridMapIdSet = new Set(manager.streamOrder.map(s => s.key));
    manager.visibleKeys = new Set(manager.gridMapIdSet);
    const [a,b,c] = manager.streamOrder;
    manager.terrain = new Map([[a.key, {}], [b.key, {farOnly: true}], [c.key, {}]]);
    manager.worldEntityMapIds.add(c.mapId);
    manager.wantsFar = s => s !== b;
    manager.loadMap = s => !!attempts.push(s.key);
    for (const now of [0, 100, 249, 250, 500, 9999]) syncSceneryDetail(renderer, now);
    assert.deepEqual(attempts, [b.key, a.key]);
    manager.terrain.delete(b.key);
    syncSceneryDetail(renderer, 10249);
    manager.terrain.set(b.key, {farOnly: true});
    syncSceneryDetail(renderer, 10499);
    assert.deepEqual(attempts, [b.key, a.key, b.key]);
    manager.loadingMapIds.set(b.key, {});
    syncSceneryDetail(renderer, 10749);
    assert.deepEqual(attempts, [b.key, a.key, b.key, a.key]);
});

test("running across the playable margin forces full before publication and cancels a stale downgrade", async () => {
    const player = {x: 3212, z: 3232};
    const state = {baseX: 3176, baseY: 3176};
    const client = {renderer: {localPlayer: player}, clientPlugins: {scenerySettings: () => ({detailDistance: 32})}};
    const work = [], deleted = [];
    const manager = new MapManager(null, {
        client, clientState: state, completedSquares: true, signal: new AbortController().signal,
        hasTerrain: (x, z) => x === 53 && z === 50,
        installSquare(key, source, current, signal) {
            const gate = Promise.withResolvers();
            work.push({gate, signal, source});
            return gate.promise.then(() => {
                if (!current()) return;
                manager.retainSquare(key, source);
                manager.setMesh(key, {farOnly: source.farOnly, bytes: 10});
            });
        },
        onDraw() {}, releaseMesh(mesh) { deleted.push(mesh.farOnly); },
    });
    const move = (x, base) => {
        player.x = x;
        state.baseX = base;
        manager.update(player, false, x, 3232, 220);
    };
    const finish = async i => {
        work[i].gate.resolve();
        await new Promise(resolve => setImmediate(resolve));
    };
    move(3212, 3176);
    assert.equal(work[0].source.farOnly, true);
    await finish(0);
    manager.renderMeshes = manager.terrain;
    assert.equal(manager.getMapForWorldTile(3392, 3232), undefined);
    move(3393, 3344);
    assert.equal(manager.isSceneReady(), false);
    assert.equal(manager.isViewSquareReady(), false);
    assert.equal(work[1].source.farOnly, false);
    assert.deepEqual(deleted, []);
    await finish(1);
    assert.ok(manager.isSceneReady() && manager.isViewSquareReady());
    const renderer = {mapManager: manager};
    for (const [i, x] of [3233,3232,3233,3232,3231].entries()) {
        move(x, 3176);
        syncSceneryDetail(renderer, i * 250);
    }
    assert.equal(work.length, 3);
    assert.ok(work[2].source.downgrade);
    move(3393, 3344);
    assert.ok(work[2].signal.aborted);
    await finish(2);
    assert.deepEqual(deleted, [true]);
    assert.equal(manager.getMapForWorldTile(3392, 3232).farOnly, false);
    manager.dispose();
    assert.deepEqual(deleted, [true, false]);
});
