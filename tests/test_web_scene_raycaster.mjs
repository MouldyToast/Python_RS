import { CameraViewport } from "../web/game/CameraViewport.js";
import assert from "node:assert/strict";
import { test } from "node:test";
import { SceneRaycaster } from "../web/game/scene/SceneRaycaster.js";
import { mapAreaAt } from "../web/render/MapAreas.js";
import { cameraView } from "../web/camera.js";
import { checkInteractions } from "../web/render/render/interact/check.js";
import { computeTileAt, screenToRay } from "../web/render/render/interact/menu2.js";
import { MapManager } from "../web/game/MapManager.js";
import { WebGLMapSquare } from "../web/render/WebGLMapSquare.js";
import { LocType } from "../web/rs/config/loctype/LocType.js";
import { buildTerrainPickData, buildTileLocData, HEIGHT_MAP_SIZE, SdMapDataLoader } from "../web/render/loader/SdMapDataLoader.js";
import { MAX_LEVELS } from "../web/game/scene/TileSurface.js";
import { VarManager } from "../web/rs/config/vartype/VarManager.js";

const options = {basePlane: 0, focalPx: 512};

function sourceScene(levelZeroLocs, ...upperPlanes) {
    return {
        types: {},
        planes: [{locations: levelZeroLocs}, ...Array.from({length: 3}, (_, i) =>
            ({locations: [], ...upperPlanes[i]}))],
    };
}

function pickerFor(scene, types, load, data = {}) {
    const square = Object.assign(Object.create(WebGLMapSquare.prototype), {
        x: 3200, z: 3200, locIdsAtLocalBuffer: [], locTypeRotsAtLocalBuffer: [], locsAnimated: [],
        heightMapTextureData: new Int16Array(MAX_LEVELS * HEIGHT_MAP_SIZE ** 2),
    }, buildTileLocData(scene), data);
    const mapManager = new MapManager(undefined, {});
    mapManager.visibleMaps.push(square);
    mapManager.visibleMapCount = 1;
    const client = {locTypeLoader: {load: id => types[id]}, varManager: new VarManager()};
    const picker = new SceneRaycaster(mapManager, client);
    picker.interactLocModelLoader = {getModelAnimated: load, clearCache() {}};
    return {picker, square, client};
}

function model(x = -64, z = 0, hidden = false) {
    return {
        verticesCount: 3, faceCount: 1, verticesX: [x, x + 128, x], verticesY: [0, 0, -128],
        verticesZ: [z, z, z], indices1: [0], indices2: [1], indices3: [2],
        faceColors3: [hidden ? -2 : -1],
    };
}

test("screenToRay projects into world space without moving the renderer camera", () => {
    const view = cameraView({yaw: 0, pitch: 0, distance: 25}, [1, 2, 3], new CameraViewport().shape(668, 334));
    const host = {
        canvas: {getBoundingClientRect: () => ({left: 10, top: 20, width: 200, height: 100})},
        interactionView: {view, baseX: 6400, baseZ: 64},
    };
    const [x, y, z] = view.ray(0, 0).eye;
    const expected = [x + 6432, y, z + 96];
    assert.deepEqual(screenToRay(host, 110, 70).eye, expected);
    assert.deepEqual(screenToRay(host, 110, 70).eye, expected);
    assert.deepEqual(view.ray(0, 0).eye, [x, y, z]);
});

test("scenery tests indexed face bounds, reports original placement and sorts front-to-back", async () => {
    const {picker} = pickerFor(sourceScene([[42, 32, 36, 10, 1], [43, 32, 38, 10, 0]]), {
        42: {id: 42, actions: ["Use"]}, 43: {id: 43, isInteractive: 1},
    }, async type => model(192, type.id === 42 ? 960 : 448, type.id === 43));
    // The ray is inside the projected bounds outside the triangle. Loc 43 is all hidden.
    const ray = {eye: [3234.9, -0.6, 3232], direction: [0, 0, 1], near: 0.25, far: 50};
    const hits = await picker.raycast(ray, options);
    assert.deepEqual(hits.map(({interactId, tileX, tileY, locTypeRot}) => [interactId, tileX, tileY, locTypeRot]),
        [[43, 3232, 3238, 10], [42, 3232, 3236, 74]]);
    assert.deepEqual(await picker.raycast(ray, {...options, maxHits: 1}), [hits[0]]);
    picker.mapManager.visibleMapCount = 0;
    assert.deepEqual(await picker.raycast(ray, options), []);
});

test("live multiloc changes use the placed footprint and the drawn form's active pose", async () => {
    const parent = Object.assign(new LocType(11355), {
        sizeX: 3, sizeY: 1, transforms: [-1, 11354, -1], transformVarp: 273, isInteractive: 1,
    });
    const visible = {id: 11354, name: "Rift", actions: ["Enter"], seqId: 3174, sizeX: 1, sizeY: 1};
    const calls = [];
    const {picker, square, client} = pickerFor(sourceScene([[11355, 32, 38, 10, 0]]),
        {[parent.id]: parent, [visible.id]: visible}, async (type, shape, rotation, seqId, frame) => {
            calls.push([type.id, shape, rotation, seqId, frame]);
            if (type === parent || frame === 0) return;
            return model();
        });
    const ray = {eye: [3233.3, -1, 3232], direction: [0, 0, 1], near: 0.25, far: 40};
    assert.deepEqual(await picker.raycast(ray, options), []);
    client.varManager.setVarp(273, 1);
    assert.deepEqual(await picker.raycast(ray, options), []);
    assert.deepEqual(calls.slice(-1), [[11354, 10, 0, 3174, 0]]);
    const active = {id: 11354, x: 32 * 128 + 192, y: 38 * 128 + 64, level: 0, seqId: 3174, frame: 5};
    square.locsAnimated = [active];
    const [hit] = await picker.raycast(ray, options);
    assert.deepEqual([hit.interactId, hit.name, hit.tileX, hit.tileY], [11355, "Rift", 3232, 3238]);
    assert.deepEqual(calls.slice(-1), [[11354, 10, 0, 3174, 5]]);
    assert.equal((await picker.raycast(ray, options)).length, 1);
    assert.equal(calls.filter(args => args.at(-1) === 5).length, 1);
    active.skeletal = true;
    assert.deepEqual(await picker.raycast(ray, options), []);
    active.frame = -1;
    assert.equal((await picker.raycast(ray, options)).length, 1);
    assert.deepEqual(calls.slice(-1), [[11354, 10, 0, -1, -1]]);
    client.varManager.setVarp(273, 0);
    assert.deepEqual(await picker.raycast(ray, options), []);
});

test("diagonal double decoration uses the adjacent wall displacement and both orientations", async () => {
    const calls = [];
    const {picker} = pickerFor(sourceScene([[1, 32, 38, 0, 0], [2, 32, 38, 8, 2]]), {
        1: {id: 1, decorDisplacement: 21}, 2: {id: 2, isInteractive: 1},
    }, async (type, shape, rotation) => {
        calls.push([type.id, shape, rotation]);
        return model();
    });
    const placements = [];
    picker.intersectLocModel = (_ray, _frame, _mesh, x, z) => {
        placements.push([x, z]);
        return placements.length === 1 ? 5 : 2;
    };
    const ray = {eye: [3232.5, -1, 3232], direction: [0, 0, 1], near: 0.25, far: 10};
    const [hit] = await picker.raycast(ray, options);
    assert.deepEqual(placements, [[3232 * 128 + 54, 3238 * 128 + 74], [3232 * 128 + 64, 3238 * 128 + 64]]);
    assert.deepEqual(calls, [[2, 4, 6], [2, 4, 4]]);
    assert.equal(hit.t, 2);
    assert.equal(hit.locTypeRot, 136);
});

test("scene placement index keeps tile slot order, source rotation, origins and loc zero", () => {
    const scene = sourceScene([
        [7, 4, 9, 10, 1], [0, 4, 9, 22, 0], [2, 4, 9, 8, 2], [1, 4, 9, 2, 3],
        [7, 4, 9, 10, 1],
    ]);
    scene.types[7] = {width: 2, length: 3};
    const {square} = pickerFor(scene, {});
    assert.deepEqual(square.getLocIdsAtLocal(0, 4, 9), [1, 2, 0, 7]);
    assert.deepEqual(square.getLocTypeRotsAtLocal(0, 4, 9), [194, 136, 22, 74]);
    assert.deepEqual(square.getLocIdsAtLocal(0, 6, 10), []);
    assert.equal(square.tilePresenceByLevel[0][10 * 64 + 6], 1);
    assert.deepEqual(square.getLocIdsAtLocal(0, 4, 64), []);
});

test("interaction plane uses the crossed tile, bridge surface and raw player plane", async () => {
    const x = 36, z = 38, tile = x * 64 + z;
    const scene = sourceScene([[0, x, z, 10, 0]],
        {locations: [[1, x, z, 10, 0]], renderFlags: {[tile]: 2}},
        {locations: [[2, x, z, 10, 0]]});
    const {picker, square} = pickerFor(scene, Array.from({length: 3}, (_, id) => ({id, isInteractive: 1})),
        async () => model());
    const ray = {eye: [3236.5, -1, 3238], direction: [0, 0, 1], near: 0.25, far: 0.75};
    const hits = async options => (await picker.raycast(ray, options)).map(hit => [hit.interactId, hit.locLevel]);
    assert.equal(square.isBridgeSurface(0, x, z), true);
    assert.deepEqual(square.getLocIdsAtLocal(0, x, z), [1]);
    assert.deepEqual(await hits(options), [[1, 0]]);
    assert.deepEqual(await hits({...options, basePlane: 1}), [[2, 1]]);
    square.bridgeSurfaceFlags[0][tile] = 0;
    assert.deepEqual(await hits(options), [[2, 1]]);
    square.bridgeSurfaceFlags[0][tile] = 1;
    square.interactionPlane = 1;
    assert.deepEqual(await hits(options), [[2, 1]]);
});

test("instance and packed scenery do not share pick meshes for the same animation frame", async () => {
    const loc = {id: 1, isInteractive: 1, seqId: 13336};
    const calls = [];
    const {picker, square} = pickerFor(sourceScene([[1, 36, 38, 10, 0]]), {1: loc},
        async (type, shape, rotation, seq, frame, contour, {fractional}) => {
            calls.push(fractional);
            return model();
        });
    const ray = {eye: [3236.5, -1, 3238], direction: [0, 0, 1], near: 0.25, far: 1};
    await picker.raycast(ray, options);
    square.instanceLocs = new Map([["36,38,0,1,10", {
        groundY: -1.5, parts: [[36 * 128 + 64, 38 * 128 + 64, 0]],
    }]]);
    await picker.raycast(ray, options);
    await picker.raycast(ray, options);
    assert.deepEqual(calls, [false, true]);
});

test("instance picking uses the rendered origin and roof cutoff for a bridge loc", async () => {
    const x = 36, z = 38, tile = x * 64 + z;
    const scene = sourceScene([], {locations: [[1, x, z, 10, 0]], renderFlags: {[tile]: 2}});
    const instanceLoc = {roofTile: [x, z], planeCullLevel: 1, groundY: 1,
        parts: [[x * 128 + 96, z * 128 + 64, 0]]};
    const {picker} = pickerFor(scene, {1: {id: 1, isInteractive: 1}}, async () => model(),
        {instanceLocs: new Map([["36,38,0,1,10", instanceLoc]])});
    const ray = {eye: [3236.75, 1.5, 3238], direction: [0, 0, 1], near: 0.25, far: 1};
    picker.roofVisibility = () => ({planeLimit: 0});
    assert.deepEqual(await picker.raycast(ray, options), []);
    picker.roofVisibility = () => ({planeLimit: 3});
    const [hit] = await picker.raycast(ray, options);
    assert.deepEqual([hit.interactId, hit.tileX, hit.tileY, hit.locLevel], [1, 3236, 3238, 0]);
});

test("deck picking inverts the rendered quarter turn and bob while keeping native loc coordinates", async () => {
    const {picker, square} = pickerFor(sourceScene([], {locations: [[42, 32, 36, 10, 0]]}),
        {42: {id: 42, name: "Helm", actions: ["Navigate"]}}, async () => model(),
        {worldViewId: 1024, interactionPlane: 1});
    const view = new Float32Array([1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1]);
    const modelView = new Float32Array([0,0,-1,0, 0,1,0,0, 1,0,0,0, 10,0.25,20,1]);
    picker.mapManager.visibleMapCount = 0;
    picker.mapAreaProvider = () => mapAreaAt(3204, 9620); // The deck uses unrelated coordinates.
    picker.worldEntityMapsProvider = () => [square];
    picker.worldEntityTransformProvider = () => ({view, modelView, originX: 3232, originZ: 3232});
    const ray = {eye: [3242, -0.75, 3251.5], direction: [1, 0, 0], near: 0.25, far: 16};
    const [hit] = await picker.raycast(ray, options);
    assert.deepEqual([hit.interactId, hit.tileX, hit.tileY, hit.locLevel, hit.worldViewId], [42, 3232, 3236, 1, 1024]);
    assert.deepEqual(await picker.raycast({...ray, eye: [3242, -1.6, 3251.5]}, options), []);
    picker.worldEntityTransformProvider = () => undefined;
    assert.deepEqual(await picker.raycast(ray, options), []);
});

test("a transformed deck terrain hit uses the deck interaction plane", () => {
    const view = new Float32Array([1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1]);
    const modelView = new Float32Array([0,0,-1,0, 0,1,0,0, 1,0,0,0, 10,0.25,20,1]);
    const floor = new Float32Array(27);
    floor[2] = 4;
    floor[9] = 1;
    floor[11] = 4;
    floor[20] = 5;
    const square = {floor, worldViewId: 1024, interactionPlane: 1,
        drawRanges: [{offset: 0, elements: 3, roofTile: [32, 36], planeCullLevel: 2}],
        getRenderBaseTileX: () => 3200, getRenderBaseTileY: () => 3200};
    const host = {
        sceneRaycaster: {mapAreaProvider: () => mapAreaAt(3204, 9620)},
        interactionView: {deckSquares: [square]},
        mapManager: {visibleMaps: [], visibleMapCount: 0},
        getWorldEntityTransformForMap: () => ({view, modelView, originX: 3232, originZ: 3232}),
    };
    const tile = computeTileAt(host, {eye: [3246.25, 2, 3251.75], direction: [0, -1, 0], near: 0, far: 10});
    assert.deepEqual(tile, {x: 3232, y: 3236, plane: 1, worldViewId: 1024});
});

test("an angled root-world pick hits the invisible bridge tile before the water behind it", () => {
    const planes = Array.from({length: 4}, () => ({
        heights: new Int16Array(4096), floorIds: new Uint32Array(4096),
        renderFlags: {}, colors: Array(4096).fill(null), overlays: {}, floorTextures: {}, locations: [],
    }));
    const bridge = 35 * 64 + 35;
    const water = 36 * 64 + 35;
    planes[0].colors[bridge] = planes[0].colors[water] = 0x305080;
    planes[1].renderFlags[bridge] = 2;
    planes[1].heights.fill(128);
    planes[1].floorIds[bridge] = 161;
    planes[1].overlays[bridge] = [null, null, 0, 0];
    const scene = {square: [50, 50], planes, types: {}, models: {}};
    const input = {scene, level: 0, allPlanes: true, layers: new Map(), heights: new Map(), scrollingLayers: new Set()};
    const mesh = new SdMapDataLoader().buildGeometry(input);
    const square = {...mesh, getLocalTileSpan: () => 64,
        getRenderBaseTileX: () => 3200, getRenderBaseTileY: () => 3200};
    const host = {mapManager: {visibleMaps: [square], visibleMapCount: 1}, getPlayerRawPlane: () => 0};
    const ray = {eye: [3234.25, 0.5, 3235.25], direction: [1, -1, 0], near: 0, far: 10};
    assert.deepEqual(computeTileAt(host, ray), {x: 3235, y: 3235, plane: 0});

    // A transparent forced-ground overlay must let the click reach the actual floor.
    planes[1].renderFlags[bridge] = 8;
    Object.assign(square, new SdMapDataLoader().buildGeometry({...input, roofCutawayGeometry: true}));
    assert.deepEqual(computeTileAt(host, ray), {x: 3236, y: 3235, plane: 0});
});

test("the raft's invisible cache overlay picks the deck ahead of the water", () => {
    const planes = Array.from({length: 4}, () => ({
        present: new Uint8Array(4096), floorIds: new Uint32Array(4096),
        renderFlags: {}, colors: [], overlays: {}, floorTextures: {},
    }));
    const tileIndex = 35 * 64 + 35;
    planes[1].present[tileIndex] = 1;
    planes[1].floorIds[tileIndex] = 161;
    planes[1].overlays[tileIndex] = [null, null, 0, 0];
    const pickData = buildTerrainPickData({planes}, (_x, _z, plane) => plane === 1 ? 32 / 128 : 0);
    assert.deepEqual([...pickData.terrainPickPlanes], [5, 5]);
    const identity = new Float32Array([1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1]);
    const modelView = identity.slice();
    modelView[12] = 64;
    const deck = {...pickData, worldViewId: 1024, interactionPlane: 1, getLocalTileSpan: () => 64,
        getRenderBaseTileX: () => 6400, getRenderBaseTileY: () => 0};
    const floor = new Float32Array(27);
    floor[0] = 3;
    floor[1] = floor[10] = floor[19] = -1.5;
    floor[2] = 3;
    floor[9] = 4;
    floor[11] = 3;
    floor[18] = 3;
    floor[20] = 4;
    const water = {floor, drawRanges: [{offset: 0, elements: 3, roofTile: [35, 35]}],
        getRenderBaseTileX: () => 6464, getRenderBaseTileY: () => 0};
    const host = {
        interactionView: {deckSquares: [deck]},
        mapManager: {visibleMaps: [water], visibleMapCount: 1},
        getWorldEntityTransformForMap: () => ({view: identity, modelView, originX: 6432, originZ: 32}),
        getPlayerRawPlane: () => 0,
    };
    const ray = {eye: [6499.25, 2, 35.25], direction: [0, -1, 0], near: 0, far: 10};
    assert.deepEqual(computeTileAt(host, ray), {x: 6435, y: 35, plane: 1, worldViewId: 1024});
    host.interactionView.deckSquares = [];
    assert.deepEqual(computeTileAt(host, ray), {x: 6499, y: 35, plane: 0});
});

test("pending scenery picks ignore a replaced scene and preserve the selected item", async () => {
    const pending = Promise.withResolvers();
    const raycaster = {raycast: () => pending.promise};
    const item = {name: "Knife"};
    const client = {
        clientState: {selectedItem: item},
        clearItemSelection: () => assert.fail("a stale click cannot clear selection"),
        useSelectedItemOnFromMenu: () => assert.fail("a stale click cannot dispatch"),
    };
    const host = {
        sceneRaycaster: raycaster,
        mapManager: {renderMeshes: new Map()},
        screenToRay: () => ({focalPx: 512}),
        getPlayerRawPlane: () => 0,
        inputManager: {
            interaction: {socket: {readyState: WebSocket.OPEN}, client, selectedItem: item},
            consumeInteraction() {return this.interaction;},
        },
    };
    const checked = checkInteractions(host);
    host.mapManager.renderMeshes = new Map();
    pending.resolve([{interactType: 1}]);
    await checked;
    assert.equal(host.pendingInteractionClick, undefined);
    assert.equal(client.clientState.selectedItem, item);
});

test("NPC picking uses pose bounds, stable fishing footprints and same-plane stacked actors", async () => {
    const {picker, square, client} = pickerFor(sourceScene([]), {}, async () => undefined);
    const types = {
        3106: {id: 3106, name: "Man", modelIds: [215]},
        1515: {id: 1515, name: "Fishing spot", modelIds: [530]},
        1: {id: 1, name: "Hidden spawn", modelIds: []},
    };
    client.npcEcs = {npcTypeLoader: {load: id => types[id]}};
    const man = {npc: {id: 87, baseType: 3107, modelType: 3106, size: 1, level: 0, spawn: {}},
        worldX: 3232.5, worldZ: 3238.5, ground: 0, height: 1.5,
        triangles: () => [[3232.5, 0, 3238.5], [3232.6, 1.4, 3238.5], [3232.4, 1.4, 3238.5]]};
    const stacked = {...man, npc: {...man.npc, id: 89}, triangles: () => []};
    const upstairs = {...man, npc: {...man.npc, id: 86, level: 1}};
    const invisible = {...man, npc: {...man.npc, id: 85, modelType: 1}};
    const fish = {...man, npc: {...man.npc, id: 88, baseType: 1515, modelType: 1515},
        worldZ: 3240.5, triangles: () => assert.fail("fishing spot must keep its spawn footprint")};
    picker.mapAreaProvider = () => mapAreaAt(3204, 9620); // Scenery hidden, actors remain.
    picker.npcCandidatesProvider = () => new Map([[square, [man, stacked, upstairs, invisible, fish]]]);

    const ray = {eye: [3232.8, 0.9, 3232], direction: [0, 0, 1], near: 0.25, far: 40};
    const hits = await picker.raycast(ray, options);
    assert.deepEqual(hits.map(hit => hit.npcServerId), [89, 87, 88]);
    const hit = hits.find(hit => hit.npcServerId === 87);
    assert.equal(hit.interactId, 3107);
    assert.equal(hit.npcType.id, 3106);
    assert.deepEqual(hit.stackedNpcs.map(npc => npc.npcServerId), [89]);
});

test("a hover uses resident loc geometry while a click can wait for the model", async () => {
    let finish;
    const cold = new Promise(resolve => {finish = resolve;});
    const {picker} = pickerFor(sourceScene([[42, 32, 36, 10, 0]]),
        {42: {id: 42, actions: ["Open"]}}, () => cold);
    const ray = {eye: [3232.5, -1, 3232], direction: [0, 0, 1], near: 0.25, far: 40};
    const hover = {...options, waitForLocMeshes: false};
    assert.deepEqual(await picker.raycast(ray, hover), []);
    const clicking = picker.raycast(ray, options);
    finish(model());
    assert.equal((await clicking)[0].interactId, 42);
    assert.equal((await picker.raycast(ray, hover))[0].interactId, 42);
});


test("an angled tile pick accepts the bridge but skips closer upper terrain with roof cutaway disabled", () => {
    const terrainPickTileOffsets = new Uint32Array(64 * 64 + 1);
    const upper = 3 * 64 + 1;
    terrainPickTileOffsets.fill(1, upper + 1);
    terrainPickTileOffsets.fill(2, upper + 2);
    const square = {
        getRenderBaseTileX: () => 3200, getRenderBaseTileY: () => 3200, getLocalTileSpan: () => 64,
        terrainPickTileOffsets,
        terrainPickVertices: Float32Array.of(-31, 1, -29, -30, 1, -29, -31, 1, -28,
            -30, 0, -29, -29, 0, -29, -30, 0, -28),
        terrainPickPlanes: Uint8Array.of((1 << 2) | 1, 1),
    };
    const host = {getPlayerRawPlane: () => 0, roofPlaneLimit: 3, roofCutawayGeometry: false,
        mapManager: {visibleMaps: [square], visibleMapCount: 1}};
    const ray = {eye: [3200.25, 2, 3203.25], direction: [1, -1, 0], near: 0, far: 10};
    assert.deepEqual(computeTileAt(host, ray), {x: 3202, y: 3203, plane: 0});
    host.getPlayerRawPlane = () => 1;
    assert.deepEqual(computeTileAt(host, ray), {x: 3201, y: 3203, plane: 1});
});

test("split-square loc anchors, roof hover and ground items follow the player without replacing meshes", async () => {
    const {picker, square, client} = pickerFor(sourceScene([[42, 16, 7, 10, 0], [43, 16, 8, 10, 0]]),
        {42: {id: 42, isInteractive: 1}, 43: {id: 43, isInteractive: 1}}, async () => model(),
        {x: 39 * 64, z: 75 * 64, interactionPlane: -1});
    const {x, z} = square;
    client.groundItems = {getStacksAt: (tx, tz) => tz === z + 7 || tz === z + 8 ? [{id: 995}] : []};
    picker.sampleHeightAt = () => 0;
    const ray = {eye: [x + 16.5, 0.1, z + 6], direction: [0, 0, 1], near: 0.25, far: 5, focalPx: 512};
    const area = mapAreaAt(x + 16, z + 8);
    assert.ok(area);
    for (const [selected, tiles] of [[undefined, [7, 8]], [area, [8]], [0, [7]], [mapAreaAt(3204, 9620), []]]) {
        picker.mapAreaProvider = () => selected;
        const hits = await picker.raycast(ray, options);
        for (const type of [1, 2]) {
            assert.deepEqual(hits.filter(hit => hit.interactType === type).map(hit => hit.tileY - z), tiles);
        }
        assert.equal(picker.pickRoofHover(ray)?.tileY, tiles.length ? z + tiles[0] : undefined);
    }
});

test("a pending click cannot open a stale menu after crossing an area boundary in the same scene", async () => {
    const pending = Promise.withResolvers();
    let area = mapAreaAt(3199, 9620);
    const click = {picked: true, socket: {readyState: WebSocket.OPEN}, client: {clientState: {}}};
    const host = {
        sceneRaycaster: {raycast: () => pending.promise, mapAreaProvider: () => area},
        mapManager: {renderMeshes: new Map()},
        screenToRay: () => ({focalPx: 512}), getPlayerRawPlane: () => 0,
        inputManager: {interaction: click, consumeInteraction: () => click},
        openWorldMenu() { assert.fail("stale menu"); },
    };
    const checked = checkInteractions(host);
    assert.equal(host.pendingInteractionClick, click);
    area = mapAreaAt(3200, 9620);
    pending.resolve([]);
    await checked;
    assert.equal(host.pendingInteractionClick, undefined);
});

test("an in-flight hover is discarded when the filter changes under a stationary pointer", async () => {
    const pending = Promise.withResolvers();
    const pointer = {clientX: 40, clientY: 30};
    const updates = [];
    let area = 0;
    const host = {
        osrsClient: {clientState: {}, setWorldMenuEntries: rows => updates.push(rows)},
        inputManager: {consumeInteraction() {}, getWorldPointer: () => pointer},
        sceneRaycaster: {raycast: () => pending.promise, mapAreaProvider: () => area},
        screenToRay: () => ({eye: [0, 1, 0], direction: [0, -1, 0], focalPx: 512, near: 0, far: 10}),
        getPlayerRawPlane: () => 0,
    };
    const first = checkInteractions(host);
    assert.ok(host.pendingHover);
    area = undefined;
    pending.resolve([]);
    await first;
    assert.equal(host.pendingHover, undefined);
    assert.deepEqual(updates, []);
    await checkInteractions(host);
    assert.equal(updates.length, 1);
});

test("weighted picks follow the baked foot and keep placement and terrain caches separate", async () => {
    const anchors = [36, 38];
    const calls = [];
    const {picker, square} = pickerFor(sourceScene(anchors.map(z => [42, 32, z, 10, 0])),
        {42: {id: 42, actions: ["Use"], contourGroundType: 2}}, async (_, shape, rotation, seq, frame, contour) => {
            calls.push(contour.entityZ);
            const y = contour.heightMap[contour.entityX >> 7][contour.entityZ >> 7] - contour.entityY;
            return {...model(), contourVerticesY: [y, y, -128]};
        });
    square.locsAnimated = anchors.map(z => ({id: 42, x: 32 * 128 + 64, y: z * 128 + 64,
        level: 0, seqId: 7, frame: 1, contour: {plane: 0, entityY: -128}}));
    const ray = {eye: [3232.5, -0.3, 3232], direction: [0, 0, 1], near: 0.25, far: 40};
    square.heightMapTextureData.fill(16);
    const tile = (36 + 6) * HEIGHT_MAP_SIZE + 32 + 6;
    square.heightMapTextureData[tile] = 24;
    for (let i = 0; i < 2; i++) {
        assert.deepEqual((await picker.raycast(ray, options)).map(hit => hit.tileY), [3238]);
    }
    assert.equal(calls.length, 2);
    square.heightMapTextureData = square.heightMapTextureData.slice();
    square.heightMapTextureData[tile] = 16;
    assert.equal((await picker.raycast(ray, options)).length, 2);
    assert.equal(calls.length, 4);
});

test("an unaligned root owns and picks scenery beyond the first 64 tiles", async () => {
    const scene = {...sourceScene([[42, 96, 100, 10, 1]]), size: 104};
    const {picker, square} = pickerFor(scene, {42: {id: 42, actions: ["Use"]}},
        async () => model(), {x: 6424, z: 104, size: 104, heightMapTextureData: new Int16Array(8 * 104 ** 2)});
    picker.mapManager.renderMeshes = new Map([["instance", square]]);
    assert.equal(picker.mapManager.getMapForWorldTile(6527, 207), square);
    assert.equal(picker.mapManager.getMapForWorldTile(6528, 207), undefined);
    const ray = {eye: [6520.5, -0.6, 200], direction: [0, 0, 1], near: 0.25, far: 50};
    const hits = await picker.raycast(ray, options);
    assert.deepEqual(hits.map(h => [h.interactId, h.tileX, h.tileY, h.locTypeRot]), [[42, 6520, 204, 74]]);
});
