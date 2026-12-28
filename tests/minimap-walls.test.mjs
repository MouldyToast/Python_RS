import assert from "node:assert/strict";
import test from "node:test";
import { MinimapImageRenderer } from "../web/rs/map/MinimapImageRenderer.js";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { registerMinimapData } from "../web/render/render/minimap.js";
import { MinimapRenderer } from "../web/widgets/gl/MinimapRenderer.js";
import { renderWidgetTreeGL } from "../web/widgets/gl/widgetsGl/renderWidgetTree.js";

function renderer() {
    const types = [{isInteractive: 0}, {isInteractive: 1}, {mapSceneId: 0, sizeX: 1, sizeY: 1}];
    return new MinimapImageRenderer({load: id => types[id]});
}

test("View B crops and merges runs, preserves corner ownership and leaves sprite occlusion to the selected zoom", async () => {
    const image = renderer();
    const scene = {size: 6, planes: [{colors: [], locPlacements: [
        [0, 0, 1, 0, 0], [0, 1, 1, 0, 0], [0, 1, 2, 0, 0], [0, 1, 3, 0, 0],
        [0, 2, 1, 2, 3], [1, 2, 2, 3, 2], [0, 2, 3, 9, 0], [1, 2, 4, 9, 1],
        [0, 3, 1, 0, 1], [2, 3, 1, 22, 0], [1, 3, 2, 0, 3], [1, 4, 2, 0, 3],
    ]}]};
    const pixels = await image.renderMinimap(scene, 0);
    const layer = image.renderScenery(scene, 0, [], 1);
    assert.deepEqual([...layer.walls], [
        0, 1, 0, 17, 1, 3, 3, 13, 1, 3, 0, 12, 1, 2, 24, 0, 1, 1, 4, 12,
        1, 0, 21, 12, 2, 3, 1, 12, 2, 2, 19, 16,
    ]);
    assert.ok(pixels.every(v => v === 1), "terrain includes no sprite or wall pixels");
    assert.deepEqual([...layer.sprites], [0, 2, 0, 1, 1, 2]);
});

test("104-tile instances use destination coordinates, hidden floors and promoted bridge walls", async () => {
    const image = renderer(), index = 101 * 104 + 82;
    const scene = {size: 104, planes: [
        {locPlacements: [[0, 101, 82, 0, 1]]},
        {renderFlags: {[index]: 8, [index + 1]: 16}, locPlacements: [[1, 101, 82, 0, 1], [0, 101, 83, 0, 0]]},
    ]};
    assert.deepEqual([...(await image.renderScenery(scene, 0)).walls], [101, 21, 49, 12]);
    assert.equal((await image.renderScenery(scene, 1)).walls.length, 0);
    scene.planes[1].locPlacements.length = 0;
    assert.deepEqual([...(await image.renderScenery(scene, 0)).walls], [101, 21, 1, 12]);
});

test("door edits replace only changed wall buffers and changed sprites reuse the same terrain", () => {
    const client = new OsrsClient(), released = [], requested = [];
    const host = client.worldRenderer = {osrsClient: client, minimapIcons: new Map(),
        widgetsOverlay: {minimap: {releaseWalls: url => released.push(url)}, textures: {evictUrl() {}}},
        requestMinimapImage: (...args) => requested.push(args), clearMinimapSources() {}};
    const square = {x: 3200, z: 3200};
    const layer = (kind, sprite = 3) => ({walls: Uint8Array.of(25, 23, kind, 12), sprites: Int16Array.of(sprite, 8, 8, 1, 1, 1)});
    registerMinimapData(host, square, {minimapBlobs: [new Blob(), new Blob()],
        minimapPalette: [client.brightness, client.brightness], minimapLayers: [layer(18), layer(0)]});
    const url = client.getMinimapImageUrl(50, 50);
    const upper = client.getMinimapImageUrl(50, 50, 1);
    registerMinimapData(host, square, {minimapLayers: [layer(19), layer(0)]});
    assert.deepEqual(released, [url]);
    assert.equal(client.getMinimapImageUrl(50, 50), url);
    assert.equal(client.minimapLayers.get(url).walls[2], 19);
    assert.deepEqual(requested, []);
    registerMinimapData(host, square, {minimapLayers: [layer(19), layer(1, 4)]});
    assert.equal(client.getMinimapImageUrl(50, 50, 1), upper);
    assert.deepEqual(client.minimapLayers.get(upper), layer(1, 4));
    for (const sprite of [8, 3]) {
        registerMinimapData(host, square, {minimapLayers: [layer(19, sprite)]});
        assert.equal(client.minimapLayers.get(url).sprites[0], sprite);
        assert.equal(client.getMinimapImageUrl(50, 50), url);
    }
    assert.deepEqual(requested, []);
    client.clearMinimapImageUrls();
    assert.equal(client.minimapLayers.size, 0);
    assert.deepEqual(released, [url, upper, upper, url]);
});

test("widget 1338 draws live item dots above walls and icons on the current floor only", () => {
    const client = new OsrsClient(), calls = [];
    const gl = {clip() {}, setMask() {}, drawQuad(texture) { calls.push(texture); },
        drawTextureBatch(texture, vertices) { calls.push([texture, vertices[0], vertices[1]]); }};
    const minimap = new MinimapRenderer(gl);
    minimap.flushWalls = () => calls.push("walls");
    const textures = {getWidgetSpriteMaskById: () => ({width: 128, height: 128, contains: () => true}),
        getTextureFromUrl: () => "terrain", peekSpriteById: () => ({texture: "icon", width: 5, height: 5}),
        getByNameToken: texture => ({texture, width: 2, height: 2})};
    const manager = {isMinimapMapVisible: () => true, isMinimapClickable: () => true};
    const view = {x: 3222.5, z: 3218.5, maps: [{x: 3176, z: 3176, size: 104}], level: 0,
        angle: 0, hidden: true, players: new Map(), npcEcs: {actors: new Map()}};
    client.renderer = {minimapView: view, getMinimapIcons: () => [{localX: 46, localY: 42, spriteId: 1}]};
    client.getMinimapImageUrl = () => "url";
    const draw = () => {
        calls.length = 0;
        renderWidgetTreeGL(gl, {contentType: 1338, spriteId: 1, x: 0, y: 0, width: 128, height: 128},
            {client, manager, textures, minimapRenderer: minimap, hitRects: [], clip: {x0: 0, y0: 0, x1: 128, y1: 128}});
        return calls;
    };
    const item = {itemId: 995, count: 1, x: 3222, z: 3218, level: 0, uid: 1};
    client.updateGroundItems([item, {...item, x: 3223, level: 1, uid: 2}]);
    assert.deepEqual(draw(), ["terrain", "walls", "icon", ["mapdots,0", 63, 63]]);
    view.level = 1;
    assert.deepEqual(draw(), ["terrain", "walls", "icon", ["mapdots,0", 67, 63]]);
    client.updateGroundItems([]);
    assert.deepEqual(draw(), ["terrain", "walls", "icon"]);
});
