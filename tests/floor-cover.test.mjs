import test from "node:test";
import assert from "node:assert/strict";
import { Scene } from "../web/rs/scene/Scene.js";
import { projectInstance, SdMapDataLoader } from "../web/render/loader/SdMapDataLoader.js";
import { fitFloorDecoration } from "../web/render/loc/FloorDecorationFit.js";
import { drawTerrain, filterSceneryRanges } from "../web/render/render/draw2.js";

function fixture() {
    const planes = Array.from({length: 4}, () => ({
        heights: new Int32Array(4096), colors: Array(4096).fill(null), floorTextures: {},
        renderFlags: {}, overlays: {}, locations: [],
    }));
    const ground = planes[0];
    ground.locations.push([1, 2, 3, 22, 0, [1]]);
    ground.colors[131] = ground.colors[132] = 0x505050;
    ground.heights[195] = 16;
    const type = {width: 1, length: 1, interactive: false, clipType: 0, contourGround: true, groundConforming: true,
        resize: [128, 128, 128], offset: [0, 0, 0], recolor: {}, retexture: {}};
    const model = {vertices: [-64,0,-64, 64,0,-64, 64,0,64, -64,0,64], faces: [0,1,2,5400, 0,2,3,5401]};
    return {scene: {square: [0, 0], planes, types: {1: type}, models: {1: model}},
        level: 0, layers: new Map(), heights: new Map(), allPlanes: true};
}

test("fitting keeps original terrain, picks and distant draws across updates and removal", () => {
    const loader = new SdMapDataLoader(), input = fixture();
    const mesh = loader.buildGeometry(input);
    const pick = 3 * 64 + 2;
    assert.equal(mesh.terrainPickTileOffsets[pick + 1] - mesh.terrainPickTileOffsets[pick], 2);
    assert.equal(mesh.indices.length, 12);
    assert.equal(mesh.nativeScenery.indices.length, 12);
    const map = {...mesh, x: 0, z: 0};
    for (const [x, visible, draws] of [[0, true, 1], [0, false, 0], [40, true, 0]]) {
        const point = {x, y: 0}, calls = [];
        const commands = filterSceneryRanges(mesh, () => visible, undefined, {map, point, lodDistance: 20});
        assert.equal(commands.length, draws);
        drawTerrain({drawElements: (_, n, type, at) => calls.push([at, n])}, map, point, 90, () => true, 20);
        assert.deepEqual(calls, [[0, 12]]);
    }
    const update = {...input, locUpdate: "loc"};
    assert.deepEqual(loader.buildGeometry(update).nativeScenery, mesh.nativeScenery);
    input.scene.planes[0].locations[0][2] = 4;
    assert.equal(loader.buildGeometry(update).nativeScenery.indices.length, 6);
    input.scene.planes[0].locations.length = 0;
    const bare = loader.buildGeometry(input);
    for (const field of ["terrainVertices", "indices", "terrainPickVertices", "terrainPickTileOffsets"])
        assert.deepEqual(bare[field], mesh[field]);
});

test("an upper overlay uses its source plane through roof and bridge visibility changes", () => {
    for (const bridge of [false, true]) {
        const input = fixture(), {planes} = input.scene;
        const upper = planes[2];
        input.level = 2;
        input.roofCutawayGeometry = true;
        upper.heights.fill(1656);
        upper.heights[196] = 1648;
        upper.overlays[131] = [0x888888, null, 0, 0];
        upper.locations = planes[0].locations.splice(0);
        if (bridge) planes[1].renderFlags[131] = 2;
        const mesh = new SdMapDataLoader().buildGeometry(input);
        const range = mesh.sceneryDrawRanges.full[0];
        assert.equal(range.planeCullLevel, bridge ? 1 : 2);
        assert.deepEqual(range.roofTile, [2, 3]);
        assert.equal(range.native.elements, 12);
        const words = mesh.nativeScenery.vertices;
        assert.ok(Array.from(words).some((word, i) => i % 3 === 1 && (word & 32767) - 16384 === 1656 - 192));
        assert.equal(mesh.drawRanges.find(r => r.batchKey === 2).elements, 6);
    }
});

const tile = {shape: -1, rotation: 0, underlay: true, corners: [0, 0, 16, 0]};
function sheet() {
    return {verticesCount: 4, verticesX: Int32Array.of(-64,64,64,-64), verticesZ: Int32Array.of(-64,-64,64,64),
        verticesY: new Int32Array(4), contourVerticesY: Int32Array.of(0,0,16,0),
        faceCount: 2, indices1: Int32Array.of(0,0), indices2: Int32Array.of(1,2), indices3: Int32Array.of(2,3),
        faceColors1: Int32Array.of(400,800), faceColors2: Int32Array.of(405,810),
        faceColors3: Int32Array.of((16 << 17) | 410,-1)};
}

test("cuts share the fold and preserve source shading, textures, alpha, priority and signed face bias", () => {
    const source = {...sheet(), faceBias: Int8Array.of(-2,2), faceRenderPriorities: Int8Array.of(4,5),
        faceAlphas: Int8Array.of(0,20), faceTextures: Int16Array.of(600,10),
        uvs: Float32Array.of(0,0, 1,0, 1,1, 0,0, 1,1, 0,1)};
    const before = structuredClone(source);
    const result = fitFloorDecoration(source, 64, 64, 0, tile);
    assert.deepEqual(source, before);
    assert.equal(result.faceCount, 4);
    assert.deepEqual([...result.faceBias], [-2,-2,2,2]);
    assert.deepEqual([...result.faceRenderPriorities], [4,4,5,5]);
    assert.deepEqual([...result.faceAlphas], [0,0,20,20]);
    assert.deepEqual([...result.faceTextures], [600,600,10,10]);
    let area = 0;
    const center = new Set();
    for (let i = 0; i < 4; i++) {
        const [a,b,c] = [result.indices1[i], result.indices2[i], result.indices3[i]].map((v,j) => {
            const x = result.verticesX[v], z = result.verticesZ[v];
            const uv = 6 * i + 2 * j;
            assert.equal(result.uvs[uv], (x + 64) / 128);
            assert.equal(result.uvs[uv+1], (z + 64) / 128);
            if (!x && !z) {
                center.add(v);
                assert.equal(result.contourVerticesY[v], 0);
                if (i < 2) assert.equal(result["faceColors" + (j + 1)][i], (8 << 17) | 405);
            }
            return [x,z];
        });
        if (i >= 2) assert.equal(result.faceColors3[i], -1);
        const cross = (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0]);
        assert.ok(cross > 0);
        area += cross / 2;
    }
    assert.equal(center.size, 1);
    assert.equal(area, 128 * 128);
});

test("flat, missing, hidden and elevated surfaces are unchanged", () => {
    const source = sheet();
    for (const ground of [undefined, {...tile, underlay: false}, {...tile, corners: [0,0,0,0]}]) {
        const flat = {...source, contourVerticesY: undefined};
        assert.equal(fitFloorDecoration(flat,64,64,0,ground), flat);
    }
    for (const other of [{...source, faceColors3: Int32Array.of(-2,-2)},
        {...source, verticesY: Int32Array.of(0,0,-20,0)}]) {
        assert.equal(fitFloorDecoration(other,64,64,0,tile), other);
    }
    for (const change of [
        p => {p.colors[131] = null;},
        (p, t) => {t.seqId = 7;},
        p => {p.locations[0][3] = 10;},
    ]) {
        const input = fixture();
        change(input.scene.planes[0], input.scene.types[1]);
        const ranges = new SdMapDataLoader().buildGeometry(input).sceneryDrawRanges;
        assert.equal((ranges.full[0] ?? ranges.ungrouped[0]).native.elements, 6, String(change));
    }
});

test("rotated instance floor fits the same height plane after a location-only update", async () => {
    const scene = new Scene(4, 8, 8), source = sheet();
    source.faceBias = Int8Array.of(0, 2);
    const part = {modelKey: 1, rotation: 0};
    const loc = {id: 1, type: 22, level: 1, heightLevel: 2, x: 2, y: 3, centerHeight: -256,
        rotation: 0, sizeX: 1, sizeY: 1, models: [part]};
    scene.locations.push(loc);
    scene.staticModels.set(1, source);
    scene.locTypeLoader = {load: () => ({squareType: () => ({interactive: false})})};
    scene.tileRenderFlags[1][2][3] = 2;
    scene.tileOverlays[2][2][3] = 1;
    scene.tileRotations[2][2][3] = 2;
    for (const row of scene.tileHeights[2]) row.fill(-256);
    scene.tileHeights[2][3][4] = -240;
    const materials = {underlays: [], overlays: [[0x505050, null]]};
    scene.tileModels = scene.tileHeights.map(blended => ({blended, tiles: new Map()}));
    scene.tileModels[2].tiles.set(19, {overlay: materials.overlays[0], shape: 0, rotation: 2});
    const instance = {regionX: 6, regionY: 6, templateChunks: scene.tileHeights.map(() => [[0]])};
    const project = async locUpdate => {
        const map = await projectInstance(scene, {instance, locUpdate}, undefined,
            {squareMaterials: async () => ({})}, new Set(), materials);
        return map.planes[1].staticLocs[0];
    };
    const first = await project();
    assert.equal(first.vertices.length, 12 * 9);
    assert.equal(first.sceneModel.level, 2);
    assert.deepEqual([...first.sceneModel.faceBias], [...Array(6).fill(0), ...Array(6).fill(2)]);
    scene.tileModels = undefined;
    const update = await project("loc");
    assert.deepEqual(update, first);
    assert.equal(source.faceCount, 2);
});
