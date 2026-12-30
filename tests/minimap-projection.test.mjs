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
    players = new Map(), actors = new Map(), local = {}, entity} = {}) {
    const quads = [];
    const batches = [];
    const renderer = {clip() {}, setMask() {}, drawQuad: (...args) => quads.push(args),
        drawTextureBatch: (texture, vertices) => batches.push([texture, ...vertices])};
    const mask = {width: 100, height: 100, xStarts: Array(100).fill(0), xWidths: Array(100).fill(100),
        contains(x, y) { return y >= 0 && y < 100 && x >= this.xStarts[y] && x <= this.xStarts[y] + this.xWidths[y]; }};
    const textures = {
        getWidgetSpriteMaskById: id => id === 2
            ? {...mask, xStarts: Array(100).fill(25), xWidths: Array(100).fill(50)} : mask,
        getByNameToken: token => token === "mapedge,0" ? {texture: "edge", width: 30, height: 30} :
            {texture: Number(token.split(",")[1]), width: 5, height: 5},
    };
    const minimapRenderer = new MinimapRenderer(renderer);
    minimapRenderer.drawRaster = (...args) => quads.push(["edge", ...args]);
    Object.assign(renderer, {scaleX: 1, scaleY: 1, gl: {canvas: {width: 100, height: 100},
        activeTexture() {}, bindTexture() {}}});
    const manager = {isMinimapMapVisible: () => state !== 2, isMinimapClickable: () => state === 0};
    const destination = {x: 3200, y: 3200};
    const client = {
        npcEcs: {actors}, worldViewManager: {getWorldEntity: id => id === 7 && entity},
        clientState: {destination}, minimapZoom: zoom, widgetManager: manager,
        groundItems: {pilesByTile: items.map(x => [{tile: {level: 0, x, y: 3200}}])},
    };
    client.renderer = {osrsClient: client};
    publishMinimapView(client.renderer, new Map(), {x: playerX, z: 3200}, 0, angle,
        players, new Map(), now, undefined, local);
    renderWidgetTreeGL(renderer, {contentType: 1338, spriteId: 1, spriteId2: 2, x: 0, y: 0, width: 100, height: 100},
        {client, manager, textures, minimapRenderer, now, hitRects: [], clip: {x0: 0, y0: 0, x1: 100, y1: 100}});
    return {client, click: minimapRenderer.clickGeometry, quads, batches};
}

test("the widget projects tile centers and inverts rotation and zoom using the click mask", () => {
    const {client, click, batches} = drawMinimap({angle: Math.PI / 2, zoom: 8});
    assert.deepEqual(client.minimapGeometry.worldToMinimap(3200.5, 3200.5), [50, 50]);
    assert.deepEqual(client.minimapGeometry.worldToMinimap(3201.5, 3200.5), [50, 58]);
    assert.deepEqual(batches[0].slice(0, 5), [0, 48, 48, 0, 0]);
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
    const [texture, x, y, width, height] = quads.at(-2);
    assert.equal(x, 46);
    assert.deepEqual(quads.at(-1), [null, 49, 49, 3, 3]);
    assert.deepEqual([texture, y, width, height], [0, 48, 5, 5]);
});


test("dot sprites sharing a texture use a single triangle batch", () => {
    const {batches} = drawMinimap({items: [3200, 3201]});
    assert.equal(batches.length, 1);
    assert.equal(batches[0].length, 1 + 2 * 6 * 4);
    assert.deepEqual(batches[0].slice(25, 29), [52, 48, 0, 0]);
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
        assert.deepEqual(edge, ["edge", 75, 40, 20, 20, 15, 15, 0, 65536, false]);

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

test("hint targets use packet indices, actor centres and sub-tile offsets and clear on removal", () => {
    const marker = opts => drawMinimap(opts).quads.find(quad => quad[0] === 1)?.slice(1, 3);
    const actor = {id: 7, level: 0, x: 3202, z: 3201, size: 2};
    try {
        Object.assign(hintArrow, {type: 1, npcId: 7});
        assert.deepEqual(marker({actors: new Map([[7, actor]])}), [58, 42]);
        assert.equal(marker({}), undefined);
        Object.assign(hintArrow, {type: 3, playerId: 7});
        assert.deepEqual(marker({players: new Map([[7, actor]])}), [56, 44]);
        assert.deepEqual(marker({local: {serverId: 7, id: 0}}), [48, 48]);
        assert.equal(marker({}), undefined);
        Object.assign(hintArrow, {type: 4, worldEntityIndex: 7});
        const position = {x: 3201 * 128, z: 3199 * 128};
        assert.deepEqual(marker({entity: {hasPosition: true, position}}), [50, 54]);
        assert.equal(marker({entity: {hasPosition: false, position}}), undefined);
        for (const [position, x, y] of [[2, 48, 48], [3, 46, 48], [4, 50, 48], [5, 48, 50], [6, 48, 46]]) {
            Object.assign(hintArrow, {type: 2, x: 3200, y: 3200, position});
            assert.deepEqual(marker({}), [x, y]);
        }
    } finally {
        clearHintArrow();
    }
});

test("edge arrows use the logical raster parity independently on each axis", () => {
    const renderer = {scaleX: 2, scaleY: 2, setMask() {},
        gl: {canvas: {width: 1546, height: 1016}, activeTexture() {}, bindTexture() {}}};
    const minimap = new MinimapRenderer(renderer);
    const calls = [];
    minimap.drawRaster = (...args) => calls.push(args);
    minimap.begin({x: 4, y: 8, width: 152, height: 152}, 0, 0.5);
    minimap.drawEdgeArrow({}, {east: 0, north: 66});
    minimap.drawEdgeArrow({}, {east: 66, north: 0});
    renderer.gl.canvas = {width: 1544, height: 1018};
    minimap.drawEdgeArrow({}, {east: -66, north: 0});
    assert.deepEqual(calls, [
        [80, 23, 20, 20, 16, 15, 65536, 0, false],
        [131, 74, 20, 20, 15, 15, 0, 65536, false],
        [29, 74, 20, 20, 15, 16, 0, -65536, false],
    ]);
});
