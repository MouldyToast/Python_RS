import assert from "node:assert/strict";
import test from "node:test";
import { clearHintArrow, hintArrow } from "../web/game/HintArrow.js";
import { decodeServerPacket } from "../web/network/packet/ServerBinaryDecoder.js";
import { handleHintArrow } from "../web/network/serverConnection/handlers/authTick.js";
import { publishMinimapView } from "../web/render/render/minimap.js";
import { WidgetManager } from "../web/widgets/WidgetManager.js";
import { MinimapRenderer } from "../web/widgets/gl/MinimapRenderer.js";
import { renderWidgetTreeGL } from "../web/widgets/gl/widgetsGl/renderWidgetTree.js";

function drawMinimap({angle = 0, zoom = 4, state = 0, playerX = 3200, now = 0, items = [3200],
    maps = [], zoomed, ready = true} = {}) {
    const quads = [];
    const batches = [];
    const renderer = {clip() {}, setMask() {}, drawQuad: (...args) => quads.push(args),
        drawTextureBatch: (texture, vertices) => batches.push([texture, ...vertices])};
    const mask = {width: 100, height: 100, radius: Math.hypot(50, 50), xStarts: Array(100).fill(0), xWidths: Array(100).fill(100),
        contains(x, y) { return y >= 0 && y < 100 && x >= this.xStarts[y] && x <= this.xStarts[y] + this.xWidths[y]; }};
    const textures = {
        getTextureFromUrl: url => url === "scaled" && !ready ? undefined : url,
        getWidgetSpriteMaskById: id => id === 2
            ? {...mask, xStarts: Array(100).fill(25), xWidths: Array(100).fill(50)} : mask,
        getByNameToken: token => token === "mapedge,0" ? {texture: "edge", width: 30, height: 30} :
            {texture: Number(token.split(",")[1]), width: 5, height: 5},
    };
    const minimapRenderer = new MinimapRenderer(renderer);
    const manager = {isMinimapMapVisible: () => state !== 2, isMinimapClickable: () => state === 0};
    const destination = {x: 3200, y: 3200};
    const client = {
        getMinimapImageUrl: (x, y) => [x, y].join(","), getZoomedMinimapImageUrl: zoomed,
        clientState: {destination}, minimapZoom: zoom, widgetManager: manager,
        groundItems: {getAllStacks: () => items.map(x => ({tile: {level: 0, x, y: 3200}}))},
    };
    client.renderer = {osrsClient: client};
    publishMinimapView(client.renderer, new Map(), {x: playerX, z: 3200}, 0, angle,
        new Map(), {actors: new Map()}, 0, undefined, {});
    client.renderer.minimapView.maps = maps;
    renderWidgetTreeGL(renderer, {contentType: 1338, spriteId: 1, spriteId2: 2, x: 0, y: 0, width: 100, height: 100},
        {client, manager, textures, minimapRenderer, now, hitRects: [], clip: {x0: 0, y0: 0, x1: 100, y1: 100}});
    return {client, click: minimapRenderer.clickGeometry, quads, batches};
}

test("the widget projects tile centers and inverts rotation and zoom using the click mask", () => {
    const {client, click, batches} = drawMinimap({angle: Math.PI / 2, zoom: 8});
    assert.deepEqual(client.minimapGeometry.worldToMinimap(3200.5, 3200.5), [50, 50]);
    assert.deepEqual(client.minimapGeometry.worldToMinimap(3201.5, 3200.5), [50, 58]);
    assert.deepEqual(batches[0].slice(0, 5), [0, 47.5, 47.5, 0, 0]);
    assert.deepEqual(click.tileAt(50, 53.9), {x: 3200, y: 3200});
    assert.deepEqual(click.tileAt(50, 54.1), {x: 3201, y: 3200});
    assert.equal(click.tileAt(24, 50), undefined);
    assert.ok(click.contains(75, 50));
    assert.equal(click.contains(76, 50), false);
    assert.equal(client.clientState.destination, undefined);
});

test("state 1 draws a destination at its tile center without registering walk input", () => {
    const {click, quads, client} = drawMinimap({state: 1, playerX: 3200.6});
    assert.equal(click, undefined);
    assert.deepEqual(client.clientState.destination, {x: 3200, y: 3200});
    const [texture, x, y, width, height] = quads.at(-1);
    assert.ok(Math.abs(x - 45.6) < 1e-8);
    assert.deepEqual([texture, y, width, height], [0, 48, 5, 5]);
});


test("dot sprites sharing a texture use a single triangle batch", () => {
    const {batches} = drawMinimap({items: [3200, 3201]});
    assert.equal(batches.length, 1);
    assert.equal(batches[0].length, 1 + 2 * 6 * 4);
    assert.deepEqual(batches[0].slice(25, 29), [51.5, 47.5, 0, 0]);
});

test("revision-243 hints dispatch through the widget as blinking markers and edge arrows", () => {
    const deliver = bytes => {
        const {payload} = decodeServerPacket("hint_arrow", Uint8Array.from(bytes));
        handleHintArrow({}, payload);
    };
    try {
        deliver([1, 0x12, 0x34, 0, 0, 0]);
        assert.deepEqual([hintArrow.type, hintArrow.npcId], [1, 0x1234]);
        deliver([10, 0x02, 0x45, 0, 0, 0]);
        assert.deepEqual([hintArrow.type, hintArrow.playerId], [3, 0x245]);
        deliver([11, 0x12, 0x34, 0x01, 0x02, 0x03]);
        assert.deepEqual([hintArrow.type, hintArrow.worldEntityIndex, hintArrow.height], [4, 0x1234, 0x010203]);

        deliver([3, 0x0c, 0x81, 0x0c, 0x80, 70]);
        const near = drawMinimap().quads.find(quad => quad[0] === 1);
        assert.deepEqual(near.slice(0, 5), [1, 50, 48, 5, 5]);
        assert.equal(drawMinimap({now: 200}).quads.some(quad => quad[0] === 1), false);

        deliver([2, 0x0c, 0xa0, 0x0c, 0x80, 70]);
        const edge = drawMinimap().quads.find(quad => quad[0] === "edge");
        assert.deepEqual(edge, ["edge", 60, 25, 30, 30, 0xffffff, 1, Math.PI / 2]);

        deliver([0, 0, 0, 0, 0, 0]);
        assert.equal(hintArrow.type, 0);
        assert.equal(drawMinimap().quads.some(quad => quad[0] === "edge"), false);
        assert.throws(() => deliver([0]), /expected 6/);
    } finally {
        clearHintArrow();
    }
});


test("compass rotates its mask-sized center crop and fills the mask runs when hidden", () => {
    const rendererCalls = [];
    const renderer = {clip() {}, drawQuad: (...args) => rendererCalls.push(args),
        drawTextureRotatedMasked: (...args) => rendererCalls.push(args)};
    const manager = new WidgetManager({});
    manager.compassSpriteId = 91;
    const widget = manager.compassWidget = {contentType: 1339, spriteId: 1179, x: 1, y: 2, width: 35, height: 35};
    const sprite = {texture: "compass", width: 51, height: 51};
    const mask = {texture: "mask", width: 33, height: 33, xStarts: [1, 1, 0], xWidths: [2, 2, 0]};
    const textures = {getWidgetSpriteMaskById: () => mask, getWidgetSpriteById: () => sprite};
    const draw = () => renderWidgetTreeGL(renderer, widget, {manager, textures, minimapRenderer: {},
        hitRects: [], clip: {x0: 0, y0: 0, x1: 100, y1: 100}});
    manager.updateCompassAngle(512);
    assert.equal(widget.spriteAngle, 49152);
    assert.ok(manager.preciseDirtyWidgets.has(widget));
    draw();
    assert.deepEqual(rendererCalls[0], [sprite, {...mask, x: 2, y: 3},
        2, 3, 33, 33, 49152, 65536, 9 / 51, 9 / 51, 1 - 9 / 51, 1 - 9 / 51]);
    rendererCalls.length = 0;
    manager.setMinimapState(3);
    draw();
    assert.deepEqual(rendererCalls, [[null, 3, 3, 2, 2, 0]]);
});

test("visible minimaps leave pending tiles unpainted and hidden minimaps stay masked", () => {
    const black = ([texture, , , w, h, rgb]) => texture === null && w === 100 && h === 100 && rgb === 0;
    assert.equal(drawMinimap().quads.some(black), false);
    assert.equal(drawMinimap({state: 2}).quads.some(black), true);
});

test("zoomed textures only replace visible terrain and preserve projection while decoding", () => {
    const requests = [];
    const options = {angle: Math.PI / 3, zoom: 2.25,
        maps: [{x: 3200, z: 3200}, {x: 3264, z: 3200}],
        zoomed(x, y, level, url) { requests.push([x, y, level, url]); return "scaled"; }};
    const pending = drawMinimap({...options, ready: false});
    const loaded = drawMinimap(options);
    assert.equal(pending.quads[0][0], "50,50");
    assert.equal(loaded.quads[0][0], "scaled");
    assert.equal(loaded.quads[1][0], "51,50");
    assert.deepEqual(loaded.quads[0].slice(1), pending.quads[0].slice(1));
    assert.deepEqual(loaded.batches, pending.batches);
    for (const result of [pending, loaded]) {
        const point = result.client.minimapGeometry.worldToMinimap(3203.5, 3201.5);
        assert.deepEqual(result.click.tileAt(...point), {x: 3203, y: 3201});
    }
    for (const zoom of [4, 8]) assert.equal(drawMinimap({...options, zoom}).quads[0][0], "50,50");
    drawMinimap({...options, state: 2});
    assert.deepEqual(requests, [[50, 50, 0, "50,50"], [50, 50, 0, "50,50"]]);
});
