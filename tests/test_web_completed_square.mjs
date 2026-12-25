import assert from "node:assert/strict";
import {test} from "node:test";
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
    for (const change of [{textureIdIndexMap: original.textureIdIndexMap}, {smoothTerrain: true},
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
    const data = {terrainVertices:new Uint32Array(3), indices:new Uint32Array(3), drawRanges:[],
        tileRenderFlags:four(flags), bridgeSurfaceFlags:four(flags), tilePresenceByLevel:four(flags),
        objSurfaceHeights:four(() => new Int16Array(4096)), tileLocOffsetsByLevel:four(() => new Uint32Array(4097)),
        tileLocIdsByLevel:four(() => new Int32Array()), tileLocTypeRotByLevel:four(() => new Uint8Array()),
        terrainPickTileOffsets:new Uint32Array(4097),terrainPickVertices:new Float32Array(9),
        terrainPickPlanes:new Uint8Array(1), heightMapTextureData:new Int16Array(46208),
        collisionDatas:four(() => ({sizeX:76,sizeY:76,flags:new Int32Array(5776)})),
        minimapIcons:four(() => []), minimapBlobs:[new Blob(["map"])], minimapPalette:[0.8],
        textures:[[7,[new Uint8Array(4)]]]};
    return completedRecord({key,data,resident,reads:[[0,6,1]],sceneryKey:"[]"});
}

test("completed storage round trip retains grounding and rejects incomplete products", () => {
    const row = structuredClone(fixture());
    assert.ok(validCompleted(row,key,input));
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
