import assert from "node:assert/strict";
import {test} from "node:test";
import {MapManager} from "../web/game/MapManager.js";
import {onLocAddChange, scheduleLocGeometryUpdate} from "../web/render/render/locs.js";
import {onLocDel, scheduleLocReload} from "../web/render/render/locs2.js";
import {pendingPlacementReload} from "../web/render/render/streaming2.js";
import {beginLocReloadBatch} from "../web/render/render/map.js";
import {LOC_RELOAD_FLUSH_DELAY_MS} from "../web/render/render/constants.js";

const key = "50,50", tile = {x: 3222, y: 3218};
const settle = () => new Promise(resolve => setImmediate(resolve));

function resident(t, prepare = () => true) {
    const counts = {}, streams = [], partials = [];
    const types = new Map([[12348,"Door"],[1276,"Tree"],[1342,"Tree stump"],[5249,"Fire"],
        [10943,"Rocks"],[11391,"Empty rocks"]]);
    const host = {locRevision: 42, locMapRevisions: new Map([[key, 17]]), locReloadVersions: new Map([[key, 3]]),
        addedLocs: new Map(), locOverrides: new Map(), locAnimationOverrides: new Map(), locAnimTimers: new Map(),
        instanceHost: {sceneryVars: {varps: {8: 4}}}, osrsClient: {manifest: {source: "cache"},
            locTypeLoader: {load: id => types.has(id) ? {name: types.get(id)} : undefined}}};
    const source = {square: [50,50], locRevision: 17, compact: true, schema: 5, revision: 243, size: 64,
        terrainBorder: new Int16Array(46208), terrainBorderBridges: new Uint8Array(5776), textureScrolls: {},
        planes: Array.from({length: 4}, () => ({heights: new Int32Array(4096), renderFlags: {}}))};
    const upload = {};
    const mesh = {host: upload, x: 3200, z: 3200, bytes: 1, locRevision: 17, reloadVersion: 3, selectorReads: [[1,8,4]],
        terrainBuffer: {}, indexBuffer: {}, heightMapTexture: {}, terrainPickTileOffsets: {}, borderRevisions: []};
    const manager = host.mapManager = upload.mapManager = new MapManager(null, {
        completedSquares: true, signal: new AbortController().signal, onDraw() {}, releaseMesh() {},
        hasTerrain: (x,y) => x === 50 && y === 50,
        readSquare: async () => ({...source, locRevision: host.locMapRevisions.get(key)}),
        getLocRevision: id => host.locMapRevisions.get(id) ?? 0,
        pendingPlacementReload: (...args) => pendingPlacementReload(host, upload, ...args),
        async installSquare(id, input, current) {
            streams.push(input.locRevision);
            if (!current()) return;
            manager.retainSquare(id, {...source, locRevision: input.locRevision});
            manager.setMesh(id, {...mesh, locRevision: input.locRevision, reloadVersion: host.locReloadVersions.get(id)});
        },
    });
    manager.retainSquare(key, source);
    manager.setMesh(key, mesh);
    manager.update({x: 3222, z: 3218});
    assert.equal(manager.gridTransitionPending, false);
    host.refreshLocGeometry = batch => {
        host.batch = beginLocReloadBatch(batch, (id, request, beforeApply) =>
            manager.reloadLocGeometry(id, request, k => host.locReloadVersions.get(k),
                async (_, prior, current, signal, square, group, revision) => {
                    const valid = await prepare({manager, signal, host, revision});
                    if (!await beforeApply(() => current() && valid) || !current()) return;
                    partials.push([group,revision]);
                    square.locRevision = revision;
                    square.reloadVersion = request.revision;
                    return {...prior, locRevision: revision};
                }), async () => {});
    };
    function scan() {
        manager.update({x: 3222.125, z: 3218});
        manager.updateMapLoads();
    }
    async function flush() {
        t.mock.timers.tick(LOC_RELOAD_FLUSH_DELAY_MS);
        await host.batch;
        await settle();
    }
    const edit = group => scheduleLocGeometryUpdate(host,tile.x,tile.y,group);
    const probe = {count(name,n=1) {counts[name] = (counts[name] ?? 0) + n;}, request() {}, mark() {}, grid() {}};
    return {manager, host, source, mesh, streams, partials, scan, flush, edit, counts, probe};
}

test("only one deferred admission per queued revision, with readiness gated on publication", async t => {
    t.mock.timers.enable({apis:["setTimeout"]});
    const gate = Promise.withResolvers();
    const f = resident(t, () => gate.promise);
    const old = globalThis.sceneProbe;
    t.after(() => {globalThis.sceneProbe = old;});
    globalThis.sceneProbe = f.probe;
    f.edit("door");
    f.scan();
    f.scan();
    assert.equal(f.counts["stream.deferred.door"],1);
    f.edit("door");
    f.scan();
    assert.equal(f.counts["stream.deferred.door"],2);
    const done = f.flush();
    await settle();
    assert.equal(f.manager.isTargetMapReady(key),false);
    assert.equal(f.manager.pendingLocReloads.size,1);
    assert.equal(f.manager.deferredLocLoads.size,0);
    assert.deepEqual(f.streams,[]);
    gate.resolve(true);
    await done;
    assert.deepEqual(f.partials,[["door",44]]);
    assert.equal(f.manager.terrain.get(key),f.mesh);
    assert.equal(f.manager.isTargetMapReady(key),true);
    assert.equal(f.counts["stream.deferred.ready"],1);
    assert.deepEqual(f.streams,[]);
});

test("interior tree, fire and rock placements and reversals use one loc refresh per batch without a probe", async t => {
    t.mock.timers.enable({apis:["setTimeout"]});
    const f = resident(t);
    const add = (id,x=3222) => onLocAddChange(f.host,id,{x,y:3218},0,10,1);
    const remove = () => onLocDel(f.host,tile,0,10,1);
    for (const change of [() => add(1276), () => {remove(); add(1342);}, () => {remove(); add(1276);},
        () => {remove(); add(5249);}, remove, () => add(10943), () => {remove(); add(11391);},
        () => {remove(); add(10943);}, () => {add(1276,3224); add(5249,3225); add(11391,3226);}]) {
        change();
        f.scan();
        assert.equal(f.manager.isTargetMapReady(key),false);
        await f.flush();
        assert.deepEqual(f.partials.pop(),["loc",f.host.locRevision]);
        assert.equal(f.manager.isTargetMapReady(key),true);
        assert.deepEqual(f.streams,[]);
    }
});

test("independent reconstruction and unproven placement ownership still admit ordinary work", t => {
    t.mock.timers.enable({apis:["setTimeout"]});
    for (const [reason, change] of Object.entries({
        mixed: f => f.edit("loc"),
        border: f => scheduleLocGeometryUpdate(f.host,3263,3220,"door"),
        neighbor: f => scheduleLocGeometryUpdate(f.host,3264,3220,"loc"),
        animation: f => scheduleLocReload(f.host,3222,3218,"door"),
        selector: f => f.host.instanceHost.sceneryVars.varps[8]++,
        unknownSelectors: f => delete f.mesh.selectorReads,
        lostTimer: f => f.host.pendingLocReloadFlushTimer = undefined,
        reload: f => f.host.locReloadVersions.set(key,99),
        placement: f => f.host.locMapRevisions.set(key,99),
        priorVersion: f => f.mesh.reloadVersion++,
        priorPlacement: f => f.mesh.locRevision++,
        earlierGap: f => { f.mesh.locRevision--; f.source.locRevision--; },
        materials: f => f.mesh.host = {},
        terrain: f => delete f.mesh.terrainBuffer,
        borderData: f => delete f.source.terrainBorder,
        invalidSource: f => f.source.square = [51,50],
        missingSource: f => f.manager.recentSquares.delete(key),
        nonResident: f => f.manager.removeSquare(key,"trim"),
        promotion: f => f.mesh.farOnly = true,
        downgrade: f => f.manager.wantsFar = () => true,
        entity: f => f.manager.worldEntityMapIds.add(f.manager.foreground[0].mapId),
        instance: f => f.host.instanceHost.instance = {},
    })) {
        const f = resident(t);
        f.edit("door");
        change(f);
        f.manager.updateMapLoads();
        assert.equal(f.streams.length,1,reason);
        assert.equal(f.manager.deferredLocLoads.size,0,reason);
        f.manager.dispose();
    }
    for (const reason of ["detail","border","refresh"]) {
        const f = resident(t);
        f.edit("loc");
        const square = f.manager.foreground[0];
        if (reason === "refresh") f.manager.refreshGrid();
        else f.manager.loadMap(square,reason === "border",false,reason === "detail");
        assert.equal(f.manager.loadingMapIds.size,1,reason);
        f.manager.dispose();
    }
});

test("unclaimed, vetoed, failed and interrupted edits recover once outside transitions", async t => {
    t.mock.timers.enable({apis:["setTimeout"]});
    t.mock.method(console,"warn",()=>{});
    for (const reason of ["unclaimed","missing","veto","failed","cancel","eviction","source","owner"]) {
        const f = resident(t, ({manager}) => {
            if (reason === "failed") throw new Error("controlled failure");
            if (reason === "cancel") manager.pendingLocReloads.get(key).controller.abort();
            if (reason === "eviction") manager.removeSquare(key,"trim");
            if (reason === "source") manager.recentSquares.delete(key);
            if (reason === "owner") manager.pendingLocReloads.delete(key);
            return reason !== "veto";
        });
        f.edit("door");
        f.scan();
        assert.deepEqual(f.streams,[]);
        if (reason === "unclaimed") f.host.pendingLocReloadMaps.clear();
        if (reason === "missing") f.manager.removeSquare(key,"trim");
        await f.flush();
        assert.deepEqual(f.partials,[],reason);
        assert.deepEqual(f.streams,[43],reason);
        assert.equal(f.manager.isTargetMapReady(key),true,reason);
        assert.equal(f.manager.loadingMapIds.size + f.manager.deferredLocLoads.size + f.manager.pendingLocReloads.size,0);
    }
});

test("a second active refresh inherits recovery and rejects the stale result", async t => {
    t.mock.timers.enable({apis:["setTimeout"]});
    const gate = Promise.withResolvers();
    const f = resident(t, ({revision}) => revision === 43 ? gate.promise : true);
    f.edit("door");
    f.scan();
    const first = f.flush();
    await settle();
    f.edit("door");
    f.scan();
    await f.flush();
    gate.resolve(true);
    await first;
    assert.deepEqual(f.partials,[["door",44]]);
    assert.deepEqual(f.streams,[]);
    assert.equal(f.manager.isTargetMapReady(key),true);
});

test("a superseded loc reply before the next flush cannot open a second admission window", async t => {
    t.mock.timers.enable({apis:["setTimeout"]});
    const gate = Promise.withResolvers();
    const f = resident(t, ({revision}) => revision === 43 ? gate.promise : true);
    f.edit("loc");
    f.scan();
    const first = f.flush();
    await settle();
    f.edit("loc");
    gate.resolve(true);
    await first;
    assert.equal(f.manager.isTargetMapReady(key),false);
    assert.equal(f.manager.deferredLocLoads.size,1);
    await f.flush();
    assert.deepEqual(f.partials,[["loc",44]]);
    assert.deepEqual(f.streams,[]);
});

test("a grid transition waits for the deferred head, and suspension cannot restart it", async t => {
    t.mock.timers.enable({apis:["setTimeout"]});
    for (const suspend of [false,true]) {
        const gate = Promise.withResolvers();
        const f = resident(t, () => gate.promise);
        f.edit("loc");
        f.manager.gridTransitionPending = true;
        f.scan();
        assert.equal(f.manager.isSceneReady(),false);
        const done = f.flush();
        await settle();
        assert.equal(f.manager.gridTransitionPending,true);
        if (suspend) f.manager.suspend();
        gate.resolve(true);
        await done;
        assert.deepEqual(f.streams,[]);
        assert.equal(f.manager.gridTransitionPending,false);
        if (suspend) assert.equal(f.manager.windowKey,undefined);
        else assert.equal(f.manager.isSceneReady(),true);
        assert.deepEqual(f.partials,suspend ? [] : [["loc",43]]);
    }
});

test("a broader edit before flush keeps the mixed batch and its neighbour eligible", async t => {
    t.mock.timers.enable({apis:["setTimeout"]});
    const f = resident(t);
    f.edit("door");
    f.scan();
    assert.equal(f.manager.deferredLocLoads.size,1);
    f.manager.gridMapIdSet.add("51,50");
    scheduleLocGeometryUpdate(f.host,3263,3225,"loc");
    assert.equal(f.host.pendingLocReloadMaps.get(key).group,"full");
    assert.equal(f.host.pendingLocReloadMaps.get("51,50").group,"loc");
    assert.equal(f.host.locMapRevisions.has("51,50"),false);
    f.manager.updateMapLoads();
    assert.equal(f.manager.deferredLocLoads.size,0);
    assert.deepEqual(f.streams,[44]);
    await settle();
    assert.equal(f.manager.isTargetMapReady(key),true);
});
