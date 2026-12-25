import assert from "node:assert/strict";
import test from "node:test";
import {createHash} from "node:crypto";
import {SceneBuilder} from "../web/rs/scene/SceneBuilder.js";
import {SdMapDataLoader} from "../web/render/loader/SdMapDataLoader.js";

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
    builder.decodeLocs(square,await files.getLocData(50,50),state.modelIndex,updates);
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
    for (const field of ["terrainBorder","terrainBorderBridges","terrainBorderRenderFlags","sourceTextureIds"])
        assert.deepEqual(square[field],expected[field],field);
    for (const [level,plane] of expected.planes.entries())
        for (const field of ["heights","colors","overlays","floorTextures","floorIds","renderFlags","underlayCorners"])
            assert.deepEqual(square.planes[level][field],plane[field],field);
    assert.equal(f.reads.filter(r=>r[0]==="terrain").length,9);
    assert.equal(scene.tileHeights[3][75][75],-720);
    assert.equal(scene.tileUnderlays[0][75][75],0);
    assert.equal(scene.tileHeights[0][70][71],scene.tileHeights[0][69][71]);
    assert.deepEqual(await f.builder.buildSquareCollision(square,{},signal),
        await control.builder.buildSquareCollision(expected,{},signal));
});

test("a failed or cancelled terrain attempt cannot leak into a clean retry", async () => {
    const {state,files} = fixture();
    const loader = new SdMapDataLoader();
    const input = {mapX:50,mapY:50,ordinary:{sceneLocUpdates:{},locUpdates:{}}};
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
