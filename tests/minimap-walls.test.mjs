import assert from "node:assert/strict";
import test from "node:test";
import { MinimapImageRenderer } from "../web/rs/map/MinimapImageRenderer.js";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { registerMinimapData } from "../web/render/render/minimap.js";
import { MinimapScenery } from "../web/widgets/gl/MinimapScenery.js";
import { MinimapRenderer } from "../web/widgets/gl/MinimapRenderer.js";
import { renderWidgetTreeGL } from "../web/widgets/gl/widgetsGl/renderWidgetTree.js";

function renderer() {
    const types = [{isInteractive: 0}, {isInteractive: 1}, {mapSceneId: 0, sizeX: 1, sizeY: 1}];
    return new MinimapImageRenderer({load: id => types[id]});
}

test("worker crops walls and retains whole tile shapes, turns, tints and sprite slots", async () => {
    const image = renderer();
    const scene = {size: 6, planes: [{colors: [], locPlacements: [
        [0, 0, 1, 0, 0], [0, 1, 1, 0, 0], [0, 1, 2, 0, 0], [0, 1, 3, 0, 0],
        [0, 2, 1, 2, 3], [1, 2, 2, 3, 2], [0, 2, 3, 9, 0], [1, 2, 4, 9, 1],
        [0, 3, 1, 0, 1], [2, 3, 1, 22, 0], [1, 3, 2, 0, 3], [1, 4, 2, 0, 3],
    ]}]};
    const pixels = await image.renderTerrain(scene, 0);
    const layer = image.renderScenery(scene, 0, [], 1);
    assert.deepEqual([...layer.walls], [
        0, 0, 0, 0, 0, 1, 0, 0, 0, 2, 0, 0,
        1, 0, 2, 3, 1, 1, 3, 6, 1, 2, 9, 0, 1, 3, 9, 5,
        2, 0, 0, 1, 2, 1, 0, 7, 3, 1, 0, 7,
    ]);
    assert.ok(pixels.every(v => v === 0), "terrain includes no sprite or wall pixels");
    assert.deepEqual([...layer.sprites], [0, 2, 0, 1, 1, 2]);
});

test("104-tile instances use destination coordinates, hidden floors and promoted bridge walls", async () => {
    const image = renderer(), index = 101 * 104 + 82;
    const scene = {size: 104, planes: [
        {locPlacements: [[0, 101, 82, 0, 1]]},
        {renderFlags: {[index]: 8, [index + 1]: 16}, locPlacements: [[1, 101, 82, 0, 1], [0, 101, 83, 0, 0]]},
    ]};
    assert.deepEqual([...(await image.renderScenery(scene, 0)).walls], [101, 82, 0, 1, 101, 82, 0, 13]);
    assert.equal((await image.renderScenery(scene, 1)).walls.length, 0);
    scene.planes[1].locPlacements.length = 0;
    assert.deepEqual([...(await image.renderScenery(scene, 0)).walls], [101, 82, 0, 1]);
});

test("door edits replace only changed wall buffers and changed sprites reuse the same terrain", () => {
    const client = new OsrsClient(), requested = [];
    const host = client.worldRenderer = {osrsClient: client, minimapIcons: new Map(),
        requestMinimapFloor: (...args) => requested.push(args), clearMinimapSources() {}};
    const square = {x: 3200, z: 3200};
    const layer = (kind, sprite = 3) => ({walls: Uint8Array.of(25, 23, 0, kind), sprites: Int16Array.of(sprite, 8, 8, 1, 1, 1)});
    registerMinimapData(host, square, {minimapTerrain: [new Uint32Array(8192), new Uint32Array(8192)],
        minimapPalette: [client.brightness, client.brightness], minimapLayers: [layer(6), layer(0)]});
    const floor = client.getMinimapFloor(50, 50);
    const upper = client.getMinimapFloor(50, 50, 1);
    const closed = floor.layer.walls, initial = floor.layer.sprites;
    const surface = new MinimapScenery();
    const mask = {width:152,height:152};
    const draw = angle => surface.prepare([{...square,size:64,terrain:floor.terrain,
        walls:floor.layer.walls,data:floor.layer.sprites}], undefined,
        {x:3225,z:3223,level:0,angle}, mask, 2);
    assert.ok(draw(0));
    const index = 82*168 + 85;
    assert.equal(surface.pixels[index], 0xff0000ee);
    assert.equal(draw(1), false);
    registerMinimapData(host, square, {minimapLayers: [layer(7), layer(0)]});
    assert.equal(client.getMinimapFloor(50, 50), floor);
    const opened = floor.layer.walls;
    assert.notEqual(opened, closed);
    assert.equal(floor.layer.sprites, initial);
    assert.equal(opened[3], 7);
    assert.ok(draw(1));
    assert.equal(surface.pixels[index], 0xff010000);
    assert.equal(surface.pixels[index+168], 0xff0000ee);
    assert.deepEqual(requested, []);
    registerMinimapData(host, square, {minimapLayers: [layer(7), layer(1, 4)]});
    assert.equal(client.getMinimapFloor(50, 50, 1), upper);
    assert.deepEqual(upper.layer, layer(1, 4));
    assert.equal(draw(1), false);
    for (const sprite of [8, 3]) {
        registerMinimapData(host, square, {minimapLayers: [layer(7, sprite)]});
        assert.equal(floor.layer.sprites[0], sprite);
        assert.equal(floor.layer.walls, opened);
        assert.equal(client.getMinimapFloor(50, 50), floor);
    }
    assert.deepEqual(requested, []);
    client.clearMinimapFloors();
    assert.equal(client.minimapFloors.size, 0);
});

test("same-tile boundary, diagonal and promoted plane overwrite only their own samples", () => {
    const image = renderer(), surface = new MinimapScenery();
    const scene = {size:64, planes:[
        {locPlacements:[[0,32,32,2,0],[1,32,32,9,1]]},
        {locPlacements:[[0,32,32,3,0]],renderFlags:{2080:8}},
    ]};
    const draw = () => {
        const {walls,sprites} = image.renderScenery(scene,0);
        surface.prepare([{x:0,z:0,size:64,walls,data:sprites}], undefined,
            {x:32,z:32,level:0}, {width:152,height:152}, 2);
        const i = 82*168+84;
        return [0,1,168,169].map(offset => surface.pixels[i+offset]);
    };
    const white = 0xffeeeeee, red = 0xff0000ee;
    assert.deepEqual(draw(), [white,white,white,red]);
    scene.planes[1].locPlacements = [];
    assert.deepEqual(draw(), [red,white,white,red]);
    scene.planes[0].locPlacements = [];
    assert.deepEqual(draw(), [0,0,0,0]);
});

test("widget 1338 draws live item dots above walls and icons on the current floor only", () => {
    const client = new OsrsClient(), calls = [];
    const gl = {clip() {}, setMask() {}, drawQuad(texture) { calls.push(texture); },
        drawTextureBatch(texture, vertices) {
            assert.equal(vertices.length, 24, "one sprite per occupied tile");
            calls.push([texture, vertices[0], vertices[1]]);
        }};
    const minimap = new MinimapRenderer(gl);
    minimap.flushLayers = () => calls.push("composite");
    const textures = {getWidgetSpriteMaskById: () => ({width: 128, height: 128, contains: () => true}),
        peekSpriteById: () => ({texture: "icon", width: 5, height: 5}),
        getByNameToken: texture => ({texture, width: 2, height: 2})};
    const manager = {isMinimapMapVisible: () => true, isMinimapClickable: () => true};
    const view = {x: 3222.5, z: 3218.5, maps: [{x: 3176, z: 3176, size: 104}], level: 0,
        angle: 0, hidden: true, players: new Map(), npcs: new Map()};
    client.renderer = {minimapView: view, getMinimapIcons: () => [{localX: 46, localY: 42, spriteId: 1}]};
    client.getMinimapFloor = () => ({layer: {sprites: new Int16Array()}});
    const draw = () => {
        calls.length = 0;
        renderWidgetTreeGL(gl, {contentType: 1338, spriteId: 1, x: 0, y: 0, width: 128, height: 128},
            {client, manager, textures, minimapRenderer: minimap, hitRects: [], clip: {x0: 0, y0: 0, x1: 128, y1: 128}});
        return calls;
    };
    const item = {itemId: 995, count: 1, x: 3222, z: 3218, level: 0, uid: 1};
    client.updateGroundItems([item, {...item, uid: 3}, {...item, x: 3223, level: 1, uid: 2}]);
    assert.deepEqual(draw(), ["composite", "icon", ["mapdots,0", 63, 63]]);
    view.level = 1;
    assert.deepEqual(draw(), ["composite", "icon", ["mapdots,0", 67, 63]]);
    client.updateGroundItems([]);
    assert.deepEqual(draw(), ["composite", "icon"]);

    // Only visible forms feed tr, even if the packet slot stays populated.
    const npc = {level: 1, x: 3222, z: 3218, type: "10477-534", modelType: 10477};
    client.npcEcs.npcTypeLoader = {load: id => ({drawMapDot: id === 10477, isInteractable: true})};
    client.npcEcs.actors.set(5, npc);
    view.npcs.set(5, npc);
    assert.deepEqual(draw(), ["composite", "icon", ["mapdots,1", 63, 63]]);
    view.npcs.set(5, {...npc, modelType: 42});
    assert.deepEqual(draw(), ["composite", "icon"]);
    view.npcs.clear();
    assert.deepEqual(draw(), ["composite", "icon"]);
});

test("linked wall pixels survive gaps in the current sprite and promoted wall", () => {
    const image = renderer(), surface = new MinimapScenery(), index = 32 * 64 + 32;
    const sprite = {width:4,height:4,frameWidth:4,frameHeight:4,x:0,y:0,pixels:new Uint8Array(64)};
    sprite.pixels.set([0,255,0,255], 4 * 5);
    const scene = {size:64, planes:[
        {locPlacements:[[0,32,32,9,1]]},
        {renderFlags:{[index]:10},locPlacements:[[2,32,32,22,0]]},
        {locPlacements:[[1,32,32,3,0]]},
    ]};
    const draw = () => {
        const {walls,sprites} = image.renderScenery(scene,0);
        surface.prepare([{x:0,z:0,size:64,walls,data:sprites}], [sprite],
            {x:32,z:32,level:0}, {width:152,height:152}, 4);
        return [0,1,2,3].map(n => surface.pixels[(80+n)*168+84+n]);
    };
    assert.deepEqual(draw(), [0xff0000ee,0xff00ff00,0xffeeeeee,0xffeeeeee]);
    scene.planes[0].locPlacements.length = 0;
    assert.deepEqual(draw(), [0xff0000ee,0xff00ff00,0,0]);
});
