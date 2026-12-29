import assert from "node:assert/strict";
import {test} from "node:test";
import {WorkerProbe} from "../tools/browser_probe.mjs";
import {snapshotMapInput} from "../web/render/loader/SdMapLoaderInput.js";
import {completedCacheKey, completedRecord, validCompleted, residentSquare, recordVarReads,
    varReadsMatch, touchesSquare} from "../web/game/worker/MapSquareCache.js";
import {resolveScenery, squareHeight} from "../web/scene_geometry.js";
import {VarManager} from "../web/rs/config/vartype/VarManager.js";

const input = {square: [50, 50], allPlanes: true, maxLevel: 3, textureIdIndexMap: new Map([[7, 0]]),
    textureSize: 1, persistentCache: true, sceneryVars: {varbits: {6: 1}}, level: 0};
const key = completedCacheKey(input);

test("queued snapshots isolate edits, layer identity and selectors", () => {
    const original = {...structuredClone(input), locUpdates: {extraLocs: []}};
    const copy = snapshotMapInput(original);
    original.locUpdates.extraLocs.push({});
    original.textureIdIndexMap.set(7, 1);
    original.sceneryVars.varbits[6] = 2;
    assert.equal(copy.sceneryVars.varbits[6], 1);
    assert.match(key, /^completed:243:2796:v1:/);
    assert.equal(completedCacheKey(copy), key);
    assert.equal(completedCacheKey({...input, level: 2, npcTypes: [2854]}), key);
    for (const change of [{textureIdIndexMap: original.textureIdIndexMap}, {smoothTerrain: true}, {hdMaterials: true},
        {textureSize: 128}, {minimizeDrawCalls: true}, {roofCutawayGeometry: true}, {square: [49,50]}])
        assert.notEqual(completedCacheKey({...input, ...change}), key);
});

test("padded exclusions cover moved endpoints, replacements and special builds", () => {
    for (const option of ["instance", "worldEntity", "locOnly", "doorOnly", "locSourceUpdate", "locUpdate",
        "minimapOnly", "pendingChange", "overrideRenderPos", "embedTextures", "farOnly"])
        assert.equal(completedCacheKey({...input, [option]: true}), undefined);
    for (const change of [{sceneLocUpdates: {locOverrides: [{}]}}, {residentAnimations: new Set([1])},
        {extraNpcs: [{}]}, {extraLocs: [{}]}, {terrainOverrides: new Map([["3200,3200,5", 1]])},
        {locOverrides: new Map([["100,200,0", {moveToX: 3194, moveToY: 3269}]])},
        {mapRegionReplacements: new Map([[49*256+51, 1]])}])
        assert.equal(completedCacheKey({...input, ...change}), undefined);
    for (const x of [3193,3194,3269,3270])
        assert.equal(touchesSquare(input.square, {x,y:3200,level:0}), x >= 3194 && x < 3270);
});

test("suppressed and visible transforms on different planes both invalidate", () => {
    const scene = {planes: [6,7].map(id => ({locations: [[id,1,1,0,0,[],{9:[4]}]]})),
        types: {6:{multiloc:{varbit:6,varp:null,variants:[9,-1]}},
                7:{multiloc:{varbit:null,varp:7,variants:[9,-1]}}}};
    const {result, reads} = recordVarReads(VarManager.fromSceneryVars(input.sceneryVars),
        vars => resolveScenery(scene, 0, {}, [], true, vars));
    assert.equal(result.plane.locations.length, 1);
    assert.deepEqual(reads, [[0,6,1],[1,7,0]]);
    assert.ok(varReadsMatch(VarManager.fromSceneryVars({...input.sceneryVars,varps:{3:1}}), reads));
    assert.ok(!varReadsMatch(VarManager.fromSceneryVars({}), reads));
});

function fixture() {
    const four = f => Array.from({length:4},f);
    const flags = () => new Uint8Array(4096);
    const resident = residentSquare({schema:5, revision:243, size:64, square:input.square, textureScrolls:{},
        terrainBorder: new Int16Array(46208), terrainBorderBridges: new Uint8Array(5776),
        planes: four(() => ({heights:Array(4096).fill(-128),renderFlags:{2:2}}))});
    const data = {terrainVertices:new Uint32Array(3), indices:new Uint32Array(3), drawRanges:[], animatedLocations:[],
        tileRenderFlags:four(flags), bridgeSurfaceFlags:four(flags), tilePresenceByLevel:four(flags),
        objSurfaceHeights:four(() => new Int16Array(4096)), tileLocOffsetsByLevel:four(() => new Uint32Array(4097)),
        tileLocIdsByLevel:four(() => new Int32Array()), tileLocTypeRotByLevel:four(() => new Uint8Array()),
        terrainPickTileOffsets:new Uint32Array(4097),terrainPickVertices:new Float32Array(9),
        terrainPickPlanes:new Uint8Array(1), heightMapTextureData:new Int16Array(46208),
        collisionDatas:four(() => ({sizeX:76,sizeY:76,flags:new Int32Array(5776)})),
        minimapIcons:four(() => []), minimapTerrain:[new Uint32Array(8192)], minimapPalette:[0.8],
        minimapLayers:[{walls:new Uint8Array(),sprites:new Int16Array()}],
        textures:[[7,[new Uint8Array(4)]]]};
    data.terrainPickTileOffsets[4096] = 1;
    return completedRecord({key,data,resident,reads:[[0,6,1]],sceneryKey:"[]"});
}

test("completed minimaps retain linked slots and reject mixed layers or out-of-range orders", () => {
    const row = structuredClone(fixture());
    const layer = row.data.minimapLayers[0];
    layer.walls = Uint8Array.of(5, 36, 9, 17);
    layer.sprites = Int16Array.of(6, 5, 36, 1, 1, -3);
    assert.ok(validCompleted(row, key, input));
    layer.walls[3] |= 8;
    assert.ok(!validCompleted(row, key, input));
    layer.walls[3] = 17;
    for (const invalid of [-4, 6]) {
        layer.sprites[5] = invalid;
        assert.ok(!validCompleted(row, key, input));
    }
});

test("completed storage round trip retains grounding and rejects incomplete products", () => {
    const row = structuredClone(fixture());
    assert.ok(validCompleted(row,key,input));
    for (const invalid of [new Blob(["old"]), new Uint32Array(8191), new Uint32Array(8193),
        new Uint32Array(8192).fill(52 << 24), new Uint32Array(8195).fill(4096)]) {
        const stale = structuredClone(row);
        stale.data.minimapTerrain[0] = invalid;
        assert.ok(!validCompleted(stale, key, input));
    }
    for (const invalid of [[0, 0, 0], [64, 0, 0, 0], [0, 64, 0, 0], [1, 2, 1, 0], [1, 2, 0, 78]]) {
        const stale = structuredClone(row);
        stale.data.minimapLayers[0].walls = Uint8Array.from(invalid);
        assert.ok(!validCompleted(stale, key, input));
    }
    const baked = structuredClone(row);
    baked.data.minimapLayers[0].sprites = Int16Array.of(6, 3, 4);
    assert.ok(!validCompleted(baked, key, input));
    const horizon = completedRecord({...row, data: {...row.data, farOnly: true}});
    assert.ok(!validCompleted(horizon, key, input));
    assert.equal(squareHeight(new Map([["50,50",row.resident]]),0,3200,3200),-1);
    assert.equal(row.resident.planes[1].renderFlags[2],2);
    for (const field of Object.keys(row.data)) {
        const copy = structuredClone(row);
        delete copy.data[field];
        assert.ok(!validCompleted(copy,key,input),field);
    }
    for (const change of [{key:"terrain:v53"}, {reads:[]}, {chunks:new Map()}, {resident:null},
        {data:{...row.data, animatedLocations:[{index:1}]}}, {data:{...row.data,textures:[]}}])
        assert.ok(!validCompleted({...row,...change},key,input));
});

test("one completed read restores current actors and materials without source work or detached chunks", async t => {
    const row = fixture();
    const vertices = new Uint32Array([3,4,5]), indices = new Uint32Array([0,0,0]);
    row.data.nativeScenery = {vertices, indices, modelTextureData:new Uint16Array(64)};
    row.data.minimapIcons[0].push({localX:1,localY:2,spriteId:10});
    row.data.tileLocIdsByLevel[0] = new Int32Array([5555,5556]);
    row.data.tileLocTypeRotByLevel[0] = new Uint8Array([1,2]);
    row.data.tileLocOffsetsByLevel[0].fill(2, 1);
    row.data.collisionDatas[0].flags[0] = 128;
    row.chunks = new Map([[1,{signature:"loc",fragment:{vertices, indices}}]]);
    const stored = completedRecord(row);
    const keys = [];
    let entry = stored, clone;
    function request(result) {
        const req = {result};
        queueMicrotask(() => req.onsuccess());
        return req;
    }
    const db = {transaction:() => ({objectStore:() => ({
        get(k) {
            keys.push(k);
            clone = structuredClone(entry);
            return request(clone);
        },
        put() {},
    })})};
    globalThis.indexedDB = {open:() => request(db)};
    t.after(() => {delete globalThis.indexedDB;});
    const {renderDataWorker} = await import("../web/game/worker/RenderDataWorker.js?completed");
    renderDataWorker.setNpcInstances([]);
    const load = (change = {}, signal = new AbortController().signal) =>
        renderDataWorker.load("map", {...input, npcTypes:[2854], ...change}, signal);
    const hit = await load({loadedTextureIds:new Set([7])});
    const restored = structuredClone(hit.result, {transfer:hit.transfer});
    assert.deepEqual(keys,[key]);
    assert.deepEqual(restored.textures,[]);
    assert.deepEqual(restored.npcModels.get(2854),{skipped:true});
    assert.equal(restored.minimapIcons[0][0].spriteId,10);
    assert.deepEqual([...restored.tileLocIdsByLevel[0]],[5555,5556]);
    assert.equal(restored.collisionDatas[0].flags[0],128);
    assert.equal(restored.terrainPickPlanes.length,1);
    assert.equal(clone.chunks.get(1).fragment.vertices[0],3);
    assert.equal(clone.data.terrainVertices.byteLength,0);
    assert.equal(stored.data.terrainVertices.length,3);
    assert.equal((await load({level:1})).result.textures.length,1);
    const cancel = new AbortController();
    const pending = load({}, cancel.signal);
    cancel.abort();
    await assert.rejects(pending,{name:"AbortError"});

    // Intercept only the private algorithms. No cache or archive is needed
    // to establish which path the real worker chooses for a malformed hit.
    const calls = [];
    const delegate = {async load(op, payload, signal, ordinary) {
        calls.push(op);
        if (op === "square") {
            const source = structuredClone(row.resident);
            for (const p of source.planes) p.locations = [];
            return {result:{...source, textures:{}, types:{}}};
        }
        assert.ok(ordinary.resident.compact);
        assert.equal(payload.scene.planes.length,4);
        return {result: "built"};
    }};
    const rebuild = async change => {
        calls.length = 0;
        const reply = await renderDataWorker.load.call(delegate, "map", {...input,
            loadedTextureIds:new Set(), locUpdates:{locAnimationOverrides:[]}, ...change}, new AbortController().signal);
        assert.deepEqual(calls,["square","terrain"]);
        assert.equal(reply.result,"built");
    };
    await rebuild({sceneryVars:{}});
    entry = {data:stored.data,reads:[]};
    await rebuild({});
    entry = undefined;
    await rebuild({});
    const attempts = keys.length;
    const probe = globalThis.sceneProbe = new WorkerProbe();
    t.after(() => { delete globalThis.sceneProbe; });
    probe.receive(1, "load");
    await rebuild({pendingChange:true});
    assert.equal(keys.length,attempts);
    const pendingCounts = probe.reply(1).counts;
    assert.equal(pendingCounts["eligibility.pending"], 1);
    assert.equal(pendingCounts["chunk.resident"], 0);
    assert.equal(pendingCounts["seed.ineligible"], 1);
    assert.equal(pendingCounts["seed.read.attempt"], undefined);
    probe.receive(2, "load");
    await rebuild({locUpdates:{extraLocs:[{}], locAnimationOverrides:[]}});
    assert.equal(keys.length, attempts + 1);
    assert.equal(keys.at(-1), key);
    const editedCounts = probe.reply(2).counts;
    assert.equal(editedCounts["eligibility.addition"], 1);
    assert.equal(editedCounts["seed.miss"], 1);
    assert.equal(editedCounts["seed.ineligible"], undefined);
    delete globalThis.sceneProbe;
    delete globalThis.indexedDB;
    const isolated = await import("../web/game/worker/RenderDataWorker.js?disabled");
    await isolated.renderDataWorker.load.call(delegate,"map",{...input,locUpdates:{locAnimationOverrides:[]}},
        new AbortController().signal);
    assert.deepEqual(calls,["square","terrain","square","terrain"]);
});

test("queued selectors, edits and changed generations cannot publish stale replies", async () => {
    const {queueLoadMap} = await import("../web/render/render/streaming2.js");
    for (const change of ["selector","edit","generation","upload"]) {
        const work = Promise.withResolvers();
        let refreshes = 0, live = true, submitted;
        const renderer = {locMapRevisions:new Map(),locReloadVersions:new Map(),
            instanceHost:{sceneryVars:structuredClone(input.sceneryVars)}};
        const host = {renderer, mapManager:{terrain:new Map(),refreshGrid(){refreshes++;}},
            squareBuildInput:() => ({...input, sceneryVars:renderer.instanceHost.sceneryVars,
                locUpdates:{locAnimationOverrides:[]}}),
            getSquareNpcBundles:() => [], worker:{queueLoad(op, snapshot) {
                assert.equal(op,"map");
                submitted = snapshot;
                return work.promise;
            }},
            uploadMaterials() {
                assert.equal(change,"upload");
                renderer.instanceHost.sceneryVars.varbits[6] = 0;
            }};
        const result = queueLoadMap(host, "50,50", {scene: {square:input.square,pendingBuild:true},
            current: () => live, signal: new AbortController().signal});
        if (change === "selector") renderer.instanceHost.sceneryVars.varbits[6] = 0;
        if (change === "edit") renderer.locReloadVersions.set("50,50", 1);
        if (change === "generation") live = false;
        const {resident,reads} = fixture();
        work.resolve({resident, reads});
        await result;
        assert.equal(submitted.sceneryVars.varbits[6],1);
        assert.equal(refreshes, Number(live));
        assert.equal(host.mapManager.terrain.size,0);
    }
});

test("installed selectors invalidate only affected maps, even without visible loc ids", async () => {
    const {GameRenderer} = await import("../web/game/GameRenderer.js");
    const reloads = [];
    const renderer = {osrsClient:{}, mapManager:{terrain:new Map([[1,{x:3200,z:3200,selectorReads:[[0,6,1]]}]])},
        reloadMultiLocSquare(...args) {reloads.push(args);}};
    GameRenderer.prototype.updateSceneryVars.call(renderer,input.sceneryVars,{varbits:{6:1,8:1}});
    assert.equal(reloads.length,0);
    GameRenderer.prototype.updateSceneryVars.call(renderer,input.sceneryVars,{});
    assert.deepEqual(reloads,[[50,50,"full"]]);
});

test("resident requests skip dispatch until actual eviction, then bypass the ordinary source reader", async () => {
    const {MapManager} = await import("../web/game/MapManager.js");
    const ready = Promise.withResolvers();
    let installed = 0;
    const manager = new MapManager(undefined,{signal:new AbortController().signal,completedSquares:true,
        readSquare(){assert.fail("unexpected source job");},releaseMesh(){},onDraw(){ready.resolve();},
        installSquare(key,descriptor,current) {
            assert.ok(current() && descriptor.pendingBuild);
            installed++;
            manager.retainSquare(key,fixture().resident);
            manager.addMap(key,{bytes:1});
        }});
    const pos = {key:"50,50",mx:50,mz:50};
    manager.retainSquare(pos.key,fixture().resident);
    manager.addMap(pos.key,{bytes:1});
    assert.equal(manager.loadMap(pos),false);
    for (let i=0;i<16;i++) manager.retainSquare(i,{});
    manager.trimSquareCache(new Map());
    assert.ok(!manager.terrain.has(pos.key));
    assert.ok(manager.loadMap(pos));
    await ready.promise;
    assert.equal(installed,1);
    manager.dispose();
});

test("a modified scene can only use the matching base as a fragment candidate", async () => {
    const {fragmentCacheKey,completedExclusion} = await import("../web/game/worker/MapSquareCache.js");
    const changed = {...input,sceneLocUpdates:{locOverrides:[{x:3195,y:3210,level:0}]}};
    assert.equal(completedExclusion(changed),"removal");
    assert.equal(completedCacheKey(changed),undefined);
    assert.equal(fragmentCacheKey(changed),key);
    for (const flag of [{locUpdate:"door"},{pendingChange:true},{farOnly:true},{worldEntity:true},{instance:true},
        {persistentCache:false},{mapRegionReplacements:new Map([[50*256+50,1]])}])
        assert.equal(fragmentCacheKey({...changed,...flag}),undefined);
    assert.notEqual(fragmentCacheKey({...changed,roofCutawayGeometry:true}),key);
});
