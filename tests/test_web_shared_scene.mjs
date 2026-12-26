import assert from "node:assert/strict";
import test from "node:test";
import {createHash} from "node:crypto";
import {BuildSteps} from "../web/common/utils/BuildSteps.js";
import {renderDataWorker} from "../web/game/worker/RenderDataWorker.js";
import {WorkerProbe} from "../tools/browser_probe.mjs";
import {SceneBuilder} from "../web/rs/scene/SceneBuilder.js";
import {resolveScenery} from "../web/scene_geometry.js";
import {createTerrainInput} from "../web/render/loader/SdMapLoaderInput.js";
import {MinimapImageRenderer} from "../web/rs/map/MinimapImageRenderer.js";
import {loadMinimap,loadMinimapData,SdMapDataLoader} from "../web/render/loader/SdMapDataLoader.js";

const materials = {underlays: [[0x1234, 8]], overlays: [[0x5678, 9]], components: {1:[37,35,89,50,1]}};
const signal = new AbortController().signal;
const hash = value => createHash("sha256").update(JSON.stringify(value)).digest("hex");

function terrain(rx, ry) {
    const data = [];
    for (let level = 0; level < 4; level++) {
        for (let x = 0; x < 64; x++) for (let y = 0; y < 64; y++) {
            if (x === 0 || y === 63) data.push(0, 9, 0, 1);
            if (x === 2 && y === 3 && level === 1) data.push(0, 52);
            data.push(0, 82, 0, 1, 3 + (rx + ry + x + y + level) % 23);
        }
    }
    return Uint8Array.from(data);
}

function locData(id, x, y, level, shape, rotation) {
    const smart = v => v < 128 ? [v] : [(v >> 8) + 128, v & 255];
    return Uint8Array.of(...smart(id + 1), ...smart((level << 12) + (x << 6) + y + 1),
        (shape << 2) | rotation, 0, 0);
}

function fixture() {
    const reads = [];
    const files = {
        async getTerrainData(x,y) {
            reads.push(["terrain",x,y]);
            if (x !== 51 || y !== 51) return terrain(x,y);
        },
        async getLocData(x,y) {
            reads.push(["loc",x,y]);
            if (x === 50 && y === 50) return locData(0,2,3,1,0,0);
            if (x === 49 && y === 50) return locData(1,63,0,0,10,1);
            return Uint8Array.of(0);
        },
    };
    const types = [0,1,2].map(id => ({id, clipType:1, sizeX:1, sizeY:2, blocksProjectile:true,
        models:{0:[3],10:[3]}, clipped:true, mergeNormals:true, seqId:-1,
        squareType:() => ({mergeNormals:true,retexture:{}})}));
    const sceneBuilder = new SceneBuilder(files, {async init(){},load:id => types[id]});
    const state = {sceneBuilder, textureIds:[8,9], modelIndex:{3:[0]}, floorMaterialsLoader:{get:async () => materials}};
    return {state, files, reads, types, builder:sceneBuilder};
}

async function legacy({state,builder,files}, updates = {}) {
    const square = await new SdMapDataLoader().load(state, {mapX:50, mapY:50},signal);
    const core = Object.fromEntries(Object.entries(updates).map(([k,changes]) =>
        [k,changes.filter(({x,y}) => x >> 6 === 50 && y >> 6 === 50)]));
    builder.decodeLocs(square,await files.getLocData(50,50),state.modelIndex,core);
    await builder.buildSquareShadows(square,signal);
    const border = await builder.buildLocBorders(square,updates,state.modelIndex,signal);
    const collision = await builder.buildSquareCollision(square,updates,signal);
    return {square,border,collision};
}

test("Stage 2 reference terrain, bridge flags, shared corners, clipping and base placements", async () => {
    const {square,border,collision} = await legacy(fixture());
    assert.equal(square.planes.length,4);
    assert.equal(square.terrainBorderBridges[9 * 76 + 8],1);
    assert.deepEqual(square.planes[1].locations,[[0,2,3,0,0,[3]]]);
    assert.deepEqual(border.locations,[[1,-1,0,10,1,[3],1,0]]);
    const terrain = square.planes.map(({heights,underlayCorners,overlays,floorIds,renderFlags,shadowCorners}) =>
        [heights,underlayCorners,overlays,floorIds,renderFlags,shadowCorners]);
    assert.deepEqual([hash(terrain),hash(square.terrainBorder),hash(collision.map(c => c.flags))], [
        "6bd9596ecc9296c516f7c245b520f9bd0ef5f24b1526d43bdbf238c932273515",
        "80a0b13bd5292aec3bfe312fbfa06ea5470d0284c041b54cbd8be96c7d24fda8",
        "0ac88365592b02ed135c5aafb509872c786cb64f5eb6aa52185b43437e818ad7",
    ]);
});

function source() {
    return {square:[50,50],size:64,textureIds:[8,9],sourceTextureIds:[],types:{},
        planes:Array.from({length:4},() => ({locations:[]}))};
}

async function shared(f, updates = {}, controller = new AbortController()) {
    const square = source();
    const steps = f.builder.buildSceneSteps(square,materials,{sceneLocUpdates:updates,locUpdates:updates},controller.signal);
    let step;
    do { step = await steps.next(); } while (!step.done);
    return {square,scene:step.value};
}

test("private terrain grid preserves all planes, clipped holes and seam corners", async () => {
    const f = fixture();
    const {square,scene} = await shared(f);
    const control = fixture();
    const raw = await control.builder.loadSquareTerrainScene(50,50,signal);
    const expected = source();
    await control.builder.buildSquareTerrain(expected,materials,signal);
    assert.equal(scene.sizeX,76);
    assert.equal(scene.tileHeights[0].length,77);
    assert.equal(scene.tileLightOcclusions[0][0].length,77);
    assert.equal(scene.tileRenderFlags[0].length,76);
    for (const field of ["tileHeights","tileRenderFlags","tileUnderlays","tileOverlays","tileShapes","tileRotations"])
        assert.deepEqual(scene[field],raw[field],field);
    for (const field of ["terrainBorder","terrainBorderBridges","sourceTextureIds"])
        assert.deepEqual(square[field],expected[field],field);
    for (const [level,plane] of expected.planes.entries())
        for (const field of ["heights","colors","overlays","floorTextures","floorIds","renderFlags","underlayCorners"])
            assert.deepEqual(square.planes[level][field],plane[field],field);
    assert.equal(f.reads.filter(r=>r[0]==="terrain").length,9);
    assert.equal(scene.tileHeights[3][75][75],-720);
    assert.equal(scene.tileUnderlays[0][75][75],0);
    assert.equal(scene.tileHeights[0][70][71],scene.tileHeights[0][69][71]);
    assert.equal(square.terrainBorderRenderFlags,undefined);
    assert.deepEqual(scene.collisionMaps,
        await control.builder.buildSquareCollision(expected,{},signal));
});

test("a failed or cancelled terrain attempt cannot leak into a clean retry", async () => {
    const {state,files} = fixture();
    const loader = new SdMapDataLoader();
    const input = {mapX:50,mapY:50,ordinary:{input:{sceneLocUpdates:{},locUpdates:{}}}};
    const original = files.getTerrainData;
    files.getTerrainData = async () => undefined;
    await assert.rejects(loader.load(state,input,signal),/Missing terrain for square 50,50/);
    const controller = new AbortController();
    files.getTerrainData = async () => {controller.abort();};
    await assert.rejects(loader.load(state,input,controller.signal),{name:"AbortError"});
    files.getTerrainData = original;
    const retry = await loader.load(state,input,signal);
    assert.equal(hash(retry.terrainBorder),"80a0b13bd5292aec3bfe312fbfa06ea5470d0284c041b54cbd8be96c7d24fda8");
    assert.ok(!("scene" in retry));
});

async function comparePlacements(updates = {}) {
    const f = fixture(), reference = fixture();
    for (const data of [f,reference]) data.types[0].transforms = [1,2];
    const control = await legacy(reference,updates);
    const {scene,square} = await shared(f,updates);
    f.builder.projectSquareLocs(square,f.builder.corePlacements(scene),f.state.modelIndex);
    const border = await f.builder.buildLocBorders(square,updates,f.state.modelIndex,signal,scene);
    assert.equal(f.reads.length,18);
    assert.equal(new Set(f.reads.map(String)).size,18);
    // Compare the raw grid with the old sparse shadow representation.
    for (const [level,plane] of control.square.planes.entries()) {
        const expected = new Map();
        for (const [x,y,v] of plane.shadowCorners) {
            const key = x * 100 + y;
            expected.set(key,Math.max(v,expected.get(key) ?? 0));
        }
        for (let x=-1;x<=65;x++) for (let y=-1;y<=65;y++)
            assert.equal(scene.tileLightOcclusions[level][x+6][y+6],expected.get(x*100+y) ?? 0);
        delete plane.shadowCorners;
    }
    assert.deepEqual(square.planes,control.square.planes);
    assert.deepEqual(square.modelIds,control.square.modelIds);
    assert.deepEqual(square.types,control.square.types);
    assert.deepEqual(scene.collisionMaps,control.collision);
    assert.deepEqual(border,control.border);
    return {scene,border,square};
}

test("one pass projects transformed bridge walls, neighbouring normals and rotated clipping", async () => {
    const {scene,square} = await comparePlacements();
    assert.deepEqual(scene.locations.map(l => [l.id,l.level,l.serverLevel,l.x,l.y,l.sizeX,l.sizeY]),
        [[1,0,0,5,6,2,1],[0,1,0,8,9,1,2]]);
    assert.deepEqual(square.planes[1].locations[0][6],{1:[3],2:[3]});
});

test("four-plane wall rotations, diagonals and overlapping projectile masks match independent clipping", async () => {
    const extraLocs = [];
    for (let level=0; level<4; level++) for (let rotation=0; rotation<4; rotation++) {
        for (const shape of [0,1,2,3,10]) extraLocs.push({
            level,rotation,shape,locId:1,x:3200+rotation*5,y:3220+shape,replacedIds:[],
        });
    }
    extraLocs.push({...extraLocs.at(-1),rotation:0,locId:2});
    const {scene} = await comparePlacements({extraLocs});
    for (const map of scene.collisionMaps) assert.ok(map.flags.some(flag => flag & 0x20000));
});

test("moves suppress the exact bridge source and append animated and rotated destinations once", async () => {
    const move = {x:3199,y:3204,level:0,locId:2,shape:10,rotation:1,replacedIds:[]};
    const {scene,border,square} = await comparePlacements({
        locOverrides:[{x:3202,y:3203,level:0,locId:0,shape:0,rotation:0}],
        extraLocs:[move,{...move,x:3202,y:3203,rotation:0}],
        locAnimationOverrides:[{...move,seqId:99}],
    });
    assert.deepEqual(scene.locations.map(l => [l.id,l.added,l.level,l.seqOverride]),
        [[1,false,0,undefined],[2,true,0,99],[2,true,1,undefined]]);
    assert.equal(border.locations.length,1);
    assert.deepEqual(square.planes[1].locations,[[2,2,3,10,0,[3]]]);
    assert.ok(scene.tileLightOcclusions[1][8][9]);
});

test("cancelling at every shared construction yield closes the attempt", async () => {
    const f = fixture(), data = terrain(50,50);
    f.files.getTerrainData = async (x,y) => x === 51 && y === 51 ? undefined : data;
    const steps = signal => f.builder.buildSceneSteps(source(),materials,{},signal);
    let yields = 0;
    for await (const _ of steps(signal)) yields++;
    assert.equal(yields,21); // nine reads, one hole, nine loc reads, placement and projection
    for (let position = 1; position <= yields; position++) {
        const controller = new AbortController();
        const attempt = steps(controller.signal);
        const next = attempt.next.bind(attempt);
        let index = 0;
        attempt.next = async () => {
            const result = await next();
            if (++index === position) controller.abort();
            return result;
        };
        await assert.rejects(new BuildSteps(controller.signal).run(attempt),{name:"AbortError"});
        assert.equal((await next()).done,true);
    }
    assert.equal((await new BuildSteps(signal).run(steps(signal))).locations.length,2);
});

test("probe separates declared holes, failed reads and missing files across isolated retries", async t => {
    const f = fixture(), probe = new WorkerProbe();
    const previous = globalThis.sceneProbe;
    globalThis.sceneProbe = probe;
    t.after(() => {globalThis.sceneProbe = previous;});
    const load = () => runAttempt(f,signal,(_attempt,square) => square);
    const getLoc = f.files.getLocData;
    f.files.mapIndex = {fileIds:{[50 << 8 | 50]:[0,1]}};
    f.files.getLocData = async () => {throw new Error("archive unavailable");};
    await assert.rejects(load(),/archive unavailable/);
    f.files.getLocData = async () => Uint8Array.of(1);
    await assert.rejects(load(),RangeError);
    f.files.getLocData = async () => undefined;
    assert.equal((await load()).incomplete,true);
    f.files.getLocData = (x,y) => x === 51 && y === 51 ? undefined : getLoc(x,y);
    const result = await load();
    assert.equal(result.incomplete,undefined);
    assert.equal(result.planes[1].locations.length,1);
    const counts = probe.active.counts;
    assert.equal(counts["shared.terrain.absent"],4);
    assert.equal(counts["shared.terrain.present"],32);
    assert.equal(counts["shared.loc.absent"],9);
    assert.equal(counts["shared.loc.missing"],1);
    assert.equal(counts["shared.loc.failed"],1);
    assert.equal(counts["shared.loc.present"],9);
    assert.equal(counts["loc.shared.completed"],8);
    assert.equal(counts["scene.shared.allocated"],4);
    assert.equal(counts["sharedBuild.released"],4);
    assert.equal(counts["sharedBuild.completed"],2);
    assert.equal(counts["shared.gridBytes"],4 * (77*77*5 + 76*76*11));
});

async function products(f, square, border, padded) {
    const mesh = {vertices:[0,0,0,64,0,0,0,0,64],faces:[0,1,2,80],materials:{}};
    for (const view of [square,border]) {
        view.models = {3:mesh};
        for (const type of Object.values(view.types)) Object.assign(type,{width:1,length:2,resize:[128,128,128],
            offset:[0,0,0],recolor:{},ambient:0,contrast:0});
    }
    square.textures = {};
    const {plane} = resolveScenery(square,0,{},[],true);
    const input = createTerrainInput({scene:square,plane,level:0,allPlanes:true,layers:new Map(),neighbors:[],
        edgeChanged:true,sceneLocUpdates:{},textureIdIndexMap:new Map([[8,0],[9,1]]),roofCutawayGeometry:true});
    input.scene.normalBorders = [border];
    const loader = new SdMapDataLoader();
    const result = loader.buildGeometry(input,signal,new Set(),padded);
    f.state.mapElementTypeLoader = {async init(){}};
    const minimap = await loadMinimapData(f.state,input,false,signal,padded);
    return [hash(result),hash(loader.buildHeightMapTexture(input)),hash(minimap)];
}

test("Stage 3 terrain, lighting, indexed models, door, roof, pick, height and icon products",async () => {
    const f = fixture();
    const {square,border} = await legacy(f);
    const expected = await products(f,square,border);
    assert.deepEqual(expected,[
        "6b8f3384cf20c714e47b95f320bf213f23ca206ac75afc401fc22d1e47db903e",
        "80a0b13bd5292aec3bfe312fbfa06ea5470d0284c041b54cbd8be96c7d24fda8",
        "2b5138fed09a6f90b0e2f87e8d7889e58df2419edbd7d23bfd46c06c30149472",
    ]);
    const candidate = fixture();
    const observed = await runAttempt(candidate,signal,(attempt,source) =>
        products(candidate,source,attempt.border,attempt.scene));
    assert.deepEqual(observed,expected);
});

// Exercise the real integrated worker boundary with fixture archives.
async function runAttempt(f, signal, consume, locUpdate) {
    const loader = new SdMapDataLoader();
    let square;
    const worker = {async load(op, input, signal, ordinary) {
        if (op === "square") {
            square = await loader.load(f.state,{mapX:50,mapY:50,ordinary},signal);
            square.textures = {};
            return {result:square};
        }
        assert.equal(op,"terrain");
        assert.equal(ordinary.scene.sizeX,76);
        return consume(ordinary,square,input);
    }};
    const mode = locUpdate ? {doorOnly:locUpdate === "door",locOnly:locUpdate === "loc",pendingChange:true} : {};
    return renderDataWorker.load.call(worker,"map",{...mode,square:[50,50],level:0,sceneLocUpdates:{},
        locUpdates:{locAnimationOverrides:[]},sceneryVars:{},textureIdIndexMap:new Map(),loadedTextureIds:new Set()},signal);
}

test("scene stays live through asynchronous consumers and unwinds on failure and abort",async t => {
    const probe = new WorkerProbe(), old = globalThis.sceneProbe;
    globalThis.sceneProbe = probe;
    t.after(() => {globalThis.sceneProbe = old;});
    for (const abort of [false,true]) {
        const cancel = new AbortController();
        let owner;
        await assert.rejects(runAttempt(fixture(),cancel.signal,async attempt => {
            owner = attempt;
            await Promise.resolve();
            assert.equal(owner.scene.locations.length,2);
            if (abort) cancel.abort();
            cancel.signal.throwIfAborted();
            throw new Error("consumer failed");
        }),abort ? {name:"AbortError"} : /consumer failed/);
        assert.equal(owner.scene,undefined);
        assert.equal(owner.border,undefined);
    }
    assert.equal(probe.active.counts["sharedLifetime.completed"],2);
    assert.equal(probe.active.counts["sharedBuild.released"],2);
});

test("initial and late minimaps agree on four cropped floors, border sprites and bridge selectors", async () => {
    const f = fixture();
    const read = f.files.getLocData;
    f.files.getLocData = (x,y) => {
        const data = read(x,y);
        return x === 50 && y === 50 ? locData(0,2,3,1,22,0) : data;
    };
    f.types[0].transforms = [2];
    f.types[0].transform = (vars,types) => types.load(vars.getVarp(6));
    f.types[2].mapFunctionId = 8;
    f.types[1].mapSceneId = 0;
    f.state.mapElementTypeLoader = {async init(){}, load:id => ({minimapVisible:true,spriteId:id+10})};
    const sprite = {frameWidth:16,frameHeight:8,x:0,y:0,pixels:new Uint8Array(16*8*4).fill(255)};
    f.state.minimapImageRenderer = new MinimapImageRenderer(f.builder.locTypeLoader,
        async () => [sprite], {getAverageHsl:async () => 123});
    const {scene,square} = await shared(f);
    const input = {scene:square,sceneLocUpdates:{},minimapVars:{varps:{6:2}},neighbors:[]};
    for (const level of [0,1,2,3]) {
        input.level = level;
        const before = f.reads.length;
        const initial = await loadMinimapData(f.state,input,true,signal,scene);
        assert.equal(f.reads.length,before);
        assert.deepEqual(initial.minimapIcons,[[{localX:2,localY:3,spriteId:18}],[],[],[]]);
        assert.deepEqual(initial.reads,[[1,6,2]]);
        const late = await loadMinimap(f.state,input,signal);
        assert.equal(f.reads.length,before+18);
        assert.deepEqual(await initial.minimapBlobs[level].arrayBuffer(), await late.blob.arrayBuffer());
    }
    const updates = {locOverrides:[{x:3202,y:3203,level:0,shape:22,rotation:0,locId:0}]};
    const changed = await shared(f,updates);
    const edited = {...input,scene:changed.square,sceneLocUpdates:updates};
    const actual = await loadMinimapData(f.state,edited,false,signal,changed.scene);
    assert.deepEqual(actual,await loadMinimapData(f.state,edited,false,signal));
    assert.deepEqual(actual.reads,[]);
    assert.deepEqual(actual.minimapIcons,[[],[],[],[]]);
});

test("only known deletions absent from a complete core are retirement candidates", async () => {
    const {retireUnmatchedRemovals} = await import("../web/render/render/locs.js");
    const wall = {x:3202,y:3203,level:0,locId:0,shape:0,rotation:0};
    const absent = {...wall,locId:2};
    const entries = [wall, absent, {...wall,locId:undefined}, {...absent,x:3199}];
    const {scene} = await shared(fixture(),{locOverrides:entries});
    assert.deepEqual([...scene.unmatched],[absent]);
    const host = {locOverrides:new Map(entries.map(loc =>
        [[loc.x,loc.y,loc.level,loc.shape,loc.rotation,loc.locId ?? -1].join(","),loc]))};
    retireUnmatchedRemovals(host,scene.unmatched);
    assert.deepEqual([...host.locOverrides.values()],[wall,entries[2],entries[3]]);
});

test("only narrow batches omit the resident and terrain product, all share collision without a completed write", async () => {
    for (const mode of ["door", "loc", "full"]) {
        const reply = await runAttempt(fixture(),signal,(attempt,source,input) => {
            assert.equal(attempt.key,undefined);
            if (mode === "full") {
                assert.equal(input.locUpdate,undefined);
                assert.ok(input.heightMapSquares.has("50,50"));
                assert.ok(attempt.resident.compact);
            } else {
                assert.equal(input.locUpdate,mode);
                assert.equal(input.heightMapSquares,null);
                assert.equal(attempt.resident,undefined);
            }
            assert.equal(attempt.scene.collisionMaps.length,4);
            assert.equal(!attempt.border,mode === "door");
            assert.equal(!attempt.scene.tileModels,mode === "door");
            return {result:{}};
        },mode);
        assert.equal(reply.result.resident,undefined);
    }
});

test("replayed bridge replacement restores fresh placements, clipping and shadows on removal", async t => {
    const {getLocUpdates, onLocAddChange} = await import("../web/render/render/locs.js");
    const {onLocDel} = await import("../web/render/render/locs2.js");
    t.mock.timers.enable({apis:["setTimeout"]});
    const tile = {x:3202, y:3203};
    const host = {addedLocs:new Map(), locOverrides:new Map(), locMapRevisions:new Map(), locRevision:0,
        locAnimationOverrides:new Map(), locAnimTimers:new Map()};
    const fresh = await comparePlacements();
    const replace = () => onLocAddChange(host, 2, tile, 0, 0, 0);
    replace();
    const first = await comparePlacements(structuredClone(getLocUpdates(host)));
    assert.deepEqual(first.square.planes[1].locations, [[2,2,3,0,0,[3]]]);
    // The installed bridge index exposes the server plane and reuses its scratch arrays.
    const ids = [], packed = [];
    host.mapManager = {getMapForWorldTile: () => ({
        getRenderBaseTileX: () => 3200, getRenderBaseTileY: () => 3200,
        getLocIdsAtLocal(level) { ids[0] = level; return ids; },
        getLocTypeRotsAtLocal(level) { packed[0] = level === 3 ? 10 : 0; return packed; },
    })};
    replace();
    const replay = structuredClone(getLocUpdates(host));
    assert.deepEqual(replay.extraLocs[0].replacedIds, [0]);
    assert.deepEqual((await comparePlacements(replay)).square.planes, first.square.planes);
    onLocDel(host, tile, 0, 0, 0);
    const restored = await comparePlacements(getLocUpdates(host));
    assert.deepEqual(restored.square.planes, fresh.square.planes);
    assert.deepEqual(restored.scene.collisionMaps, fresh.scene.collisionMaps);
    assert.deepEqual(restored.scene.tileLightOcclusions, fresh.scene.tileLightOcclusions);
});
