import { instanceHost, instanceProduct } from "./fixtures/instance.mjs";
import assert from "node:assert/strict";
import test from "node:test";
import { MapManager } from "../web/game/MapManager.js";
import { WebGLOsrsRenderer } from "../web/render/WebGLOsrsRenderer.js";
import { clearInstance, loadInstanceScene, scheduleInstanceLocUpdate } from "../web/render/render/instance.js";
import { publishMinimapView } from "../web/render/render/minimap.js";
import { MinimapRenderer } from "../web/widgets/gl/MinimapRenderer.js";
import { renderWidgetTreeGL } from "../web/widgets/gl/widgetsGl/renderWidgetTree.js";

function world() {
    const client = {clientState: {}, setWorldMenuEntries() {},
        groundItems: {pilesByTile: new Map()}, getMinimapFloor: () => ({layer: {sprites: new Int16Array()}})};
    client.renderer = Object.assign(Object.create(WebGLOsrsRenderer.prototype), {osrsClient: client, minimapIcons: new Map()});
    return client.renderer;
}

test("landmarks, overlays and clicks round separately across a fractional square crossing", () => {
    const host = world(), client = host.osrsClient;
    const calls = [];
    const renderer = {clip() {}, setMask() {}, drawQuad(...args) { calls.push(args); }};
    const minimapRenderer = new MinimapRenderer(renderer);
    const textures = {
        getWidgetSpriteMaskById: () => ({width: 128, height: 128, contains: () => true}),
        peekSpriteById: id => ({texture: id, width: 15, height: 15}),
    };
    const manager = {isMinimapMapVisible: () => true, isMinimapClickable: () => true};
    const square = {x: 3200, z: 3200};
    const squares = new Map([["50,50", square]]);
    host.registerMinimapData(square, {minimapIcons: [[], [{localX: 63, localY: 25, spriteId: 77}]]});
    // Signed 16.16 sine and cosine from the reference's 14-bit yaw table.
    const turns = [[0, 0, 65536], [0.41, 26120, 60105], [Math.PI / 2, 65536, 0], [-0.93, -52534, 39180]];
    for (const [angle, sin, cos] of turns) for (let zoom = 2; zoom <= 8; zoom += 0.25) {
        client.minimapZoom = zoom;
        for (let step = 0; step <= 128; step++) {
            calls.length = 0;
            publishMinimapView(host, squares, {x: 3263 + step / 128, z: 3225 + step / 256},
                1, angle, new Map(), new Map(), 0, undefined, {hidden: true});
            renderWidgetTreeGL(renderer, {contentType: 1338, spriteId: 1, x: 0, y: 0, width: 128, height: 128},
                {client, manager, textures, minimapRenderer, hitRects: [], clip: {x0: 0, y0: 0, x1: 128, y1: 128}});
            const [[id, x, y, w, h, , , rotation]] = calls;
            assert.deepEqual([id, w, h, rotation], [77, 15, 15, 0]);
            // The icon is at (3263.5, 3225.5). Odd steps include half a fine unit in Z.
            const east = Math.trunc(-step * zoom / 128);
            const north = Math.trunc(-Math.floor(step / 2) * zoom / 128);
            assert.equal(x, 57 + Math.floor((east * cos + north * sin) / 65536));
            assert.equal(y, 57 - Math.floor((north * cos - east * sin) / 65536));

            // Perspective shifts signed Y, then clicks rotate integer screen pixels back.
            const [px, py] = client.minimapGeometry.worldToMinimap(3263.5, 3225.5);
            assert.equal(px, x + 7);
            assert.equal(py, 64 + Math.floor((east * sin - north * cos) / 65536));
            const u = Math.floor(((px - 64) * cos + (py - 64) * sin) / 65536);
            const v = Math.floor(((py - 64) * cos - (px - 64) * sin) / 65536);
            assert.deepEqual(minimapRenderer.clickGeometry.tileAt(px, py), {
                x: 3263 + Math.floor((64 + step + Math.trunc(u * 128 / zoom)) / 128),
                y: 3225 + Math.floor((64 + Math.floor(step / 2) - Math.trunc(v * 128 / zoom)) / 128),
            });
            assert.equal(host.minimapView.z, 3225.5 + step / 256);
        }
    }
});

test("widget 1338 interleaves landmark columns across floors, square arrivals and edits", () => {
    const host = world(), client = host.osrsClient;
    const drawn = [], requested = [];
    const gl = {clip() {}, setMask() {}, drawQuad(id) { drawn.push(id); }};
    const minimapRenderer = new MinimapRenderer(gl);
    let missing;
    const textures = {
        getWidgetSpriteMaskById: () => ({width: 128, height: 128}),
        peekSpriteById(id) {
            requested.push(id);
            if (id !== missing) return {texture: id, width: 15, height: 15};
        },
    };
    const manager = {isMinimapMapVisible: () => true, isMinimapClickable: () => false};
    const south = {x: 3136, z: 2304}, north = {x: 3136, z: 2368}, east = {x: 3200, z: 2304};
    const icon = (localX, localY, spriteId) => ({localX, localY, spriteId});
    const top = [icon(58, 0, 1), icon(59, 1, 3), icon(62, 0, 5)];
    const bottom = [icon(59, 63, 2), icon(61, 62, 4)];
    const squares = new Map();
    function draw(z, level = 0, reverse = false) {
        drawn.length = requested.length = 0;
        publishMinimapView(host, squares, {x: 3196, z}, level, 0, new Map(), new Map(), 0, undefined, {hidden: true});
        if (reverse) host.minimapView.maps.reverse();
        renderWidgetTreeGL(gl, {contentType: 1338, spriteId: 1, x: 0, y: 0, width: 128, height: 128},
            {client, manager, textures, minimapRenderer, hitRects: [], clip: {x0: 0, y0: 0, x1: 128, y1: 128}});
        return drawn;
    }
    for (const reverse of [false, true]) {
        squares.clear();
        const arrivals = [["49,36", south, bottom], ["49,37", north, top], ["50,36", east, [icon(0, 63, 6)]]];
        for (const [key, square, icons] of reverse ? arrivals.reverse() : arrivals) {
            squares.set(key, square);
            host.registerMinimapData(square, {minimapIcons: [icons]});
        }
        // X=3195 ties across the seam. The southern icon must come first.
        missing = 3;
        assert.deepEqual(draw(2367.25, 0, reverse), [1, 2, 4, 5, 6]);
        assert.deepEqual(requested, [1, 2, 3, 4, 5, 6]);
        missing = undefined;
        assert.deepEqual(draw(2367.75, 0, reverse), [1, 2, 3, 4, 5, 6]);
        host.registerMinimapData(north, {minimapIcons: [[icon(60, 1, 7)], [icon(60, 1, 8)]]});
        assert.deepEqual(draw(2367.75), [2, 7, 4, 6]);
        assert.deepEqual(draw(2367.75, 1), [8]);
        host.registerMinimapData(north, {minimapIcons: [[]]});
        host.clearMinimapIconsForMap(50, 36);
        assert.deepEqual(draw(2367.75), [2, 4]);
    }
});

test("landmark distance uses truncated offsets and includes the 80-pixel boundary", () => {
    const calls = [];
    const minimap = new MinimapRenderer({setMask() {}, drawQuad(...args) { calls.push(args); }});
    const sprite = {texture: 15, width: 16, height: 13};
    const view = {x: 3180.25, z: 3178.5};
    minimap.begin({x: 7, y: 9, width: 153, height: 151}, 0, 0.5);
    minimap.drawLandmark(sprite, 3220, 3178, view); // 80.5 truncates to 80
    minimap.drawLandmark(sprite, 3220, 3179, view);
    minimap.drawLandmark(sprite, 3140, 3178, view);
    assert.deepEqual(calls.map(call => call.slice(0, 5)), [[15, 155, 78, 16, 13], [15, -4, 78, 16, 13]]);
});

test("landmark origins land on physical pixels at every interface scale and zoom", () => {
    const gl = {setMask() {}, drawQuad(texture, x, y) { this.x = x; this.y = y; }};
    const minimap = new MinimapRenderer(gl);
    const sprite = {texture: 12, width: 15, height: 15};
    const view = {x: 3222.25, z: 3218.625};
    for (let percent = 100; percent <= 400; percent++) {
        const scale = percent / 100;
        gl.scaleX = 677 / (677 / scale);
        gl.scaleY = 643 / (643 / scale);
        for (let zoom = 2; zoom <= 8; zoom += 0.25) {
            minimap.begin({x: 6, y: 11, width: 152, height: 152}, Math.PI / 2, zoom / 4);
            minimap.drawLandmark(sprite, 3224, 3217, view);
            const x = 75 - Math.trunc(1.125 * zoom), y = 80 + Math.trunc(2.25 * zoom);
            assert.equal(gl.x, Math.round(x * percent / 100) / gl.scaleX);
            assert.equal(gl.y, Math.round(y * percent / 100) / gl.scaleY);
        }
    }
});

test("an omitted floor survives a partial update, an empty one clears and eviction releases the rest", () => {
    const host = world(), manager = new MapManager(null, {releaseMesh() {}});
    const square = {x: 3200, z: 3200, bytes: 0};
    host.setMapManager(manager);
    manager.addMap("50,50", square);
    host.registerMinimapData(square, {minimapIcons: [[1], [2], [3], [4]]});
    host.registerMinimapData(square, {minimapIcons: [[], [5]]});
    assert.equal(host.getMinimapIcons(50, 50), undefined);
    assert.deepEqual(host.getMinimapIcons(50, 50, 1), [5]);
    assert.deepEqual(host.getMinimapIcons(50, 50, 2), [3]);
    manager.removeSquare("50,50", "expiry");
    assert.equal(host.minimapIcons.size, 0);
});

test("instance refresh publishes only combined coordinates and leaving clears them", async () => {
    const renderer = world();
    renderer.minimapRequests = new WeakMap();
    const map = {x: 3176, z: 3176, size: 104, source: {planes: [{colors: [42]}]}, minimapIcons: [[{localX: 25, localY: 26, spriteId: 10}]]};
    const key = "50,50";
    const host = renderer.instanceHost = instanceHost(async (_, input) => ({
        ...instanceProduct(), minimapMap: input.locUpdate ? {
            source: {planes: [{locPlacements: [[1535, 25, 26, 0, 3]]}]},
            minimapIcons: [[{localX: 25, localY: 26, spriteId: 12}]],
        } : map,
    }), renderer);
    await loadInstanceScene(host, [], 403, 403);
    assert.deepEqual(renderer.getMinimapIcons(49, 49), map.minimapIcons[0]);
    await scheduleInstanceLocUpdate(host, new Map([[key, {group: "loc"}]]));
    assert.deepEqual(renderer.getMinimapIcons(49, 49), [{localX: 25, localY: 26, spriteId: 12}]);
    assert.equal(renderer.getMinimapIcons(50, 50), undefined);
    assert.deepEqual(map.source.planes[0], {colors: [42], locPlacements: [[1535, 25, 26, 0, 3]]});
    clearInstance(host);
    assert.equal(renderer.minimapIcons.size, 0);
});

test("dot batches and marker origins stay aligned at all zooms and display scales", () => {
    const gl = {setMask() {}, drawQuad(texture, x, y) { this.x = x; this.y = y; }};
    const minimap = new MinimapRenderer(gl);
    const view = {x: 3200.751, z: 3200.257};
    const dot = {width: 4, height: 5, texture: 1};
    const flag = {width: 15, height: 30, trimX: 1};
    for (const density of [1, 2, 3]) for (let percent = 100; percent <= 400; percent++) {
        const units = density * percent;
        gl.scaleX = 677 / (677 / (units / 100));
        gl.scaleY = 643 / (643 / (units / 100));
        const pixel = n => Math.round(n * units / 100);
        for (let zoom = 2; zoom <= 8; zoom += 0.25) {
            minimap.begin({x: 6, y: 11, width: 152, height: 152}, -Math.PI / 2, zoom / 4);
            const point = minimap.projectMarker(3193.5, 3205.5, view);
            const x = 82 - Math.trunc(5.25 * zoom), y = 87 + Math.trunc(7.25 * zoom);
            minimap.queueDot(dot, point);
            assert.equal(minimap.dotBuffer[0], Math.fround(pixel(x - 2) / gl.scaleX));
            assert.equal(minimap.dotBuffer[1], Math.fround(pixel(y - 2) / gl.scaleY));
            minimap.drawMarker(flag, point);
            const masked = (82 - x) ** 2 + (87 - y) ** 2 > 2500;
            assert.equal(gl.x, pixel(x - (masked ? 8 : 7)) / gl.scaleX);
            assert.equal(gl.y, pixel(y - 15) / gl.scaleY);
            minimap.drawLocalPlayer();
            assert.equal(gl.x, pixel(81) / gl.scaleX);
            assert.equal(gl.y, pixel(86) / gl.scaleY);
        }
    }
});
