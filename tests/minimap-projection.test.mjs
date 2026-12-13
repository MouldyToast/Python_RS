import assert from "node:assert/strict";
import test from "node:test";
import { publishMinimapView } from "../web/render/render/minimap.js";
import { MinimapRenderer } from "../web/widgets/gl/MinimapRenderer.js";
import { renderWidgetTreeGL } from "../web/widgets/gl/widgetsGl/renderWidgetTree.js";

function drawMinimap({angle = 0, zoom = 4, state = 0, playerX = 3200} = {}) {
    const quads = [];
    const renderer = {clip() {}, setMask() {}, drawQuad: (...args) => quads.push(args)};
    const mask = {width: 100, height: 100, xStarts: Array(100).fill(0), xWidths: Array(100).fill(100)};
    const textures = {
        getWidgetSpriteMaskById: id => id === 2
            ? {...mask, xStarts: Array(100).fill(25), xWidths: Array(100).fill(50)} : mask,
        getSpriteGroupFrame: (_, frame) => ({texture: frame, width: 5, height: 5}),
    };
    const minimapRenderer = new MinimapRenderer(renderer, textures);
    const manager = {isMinimapMapVisible: () => state !== 2, isMinimapClickable: () => state === 0};
    const destination = {x: 3200, y: 3200};
    const client = {
        clientState: {destination}, minimapZoom: zoom, widgetManager: manager,
        groundItems: {getAllStacks: () => [{tile: {level: 0, x: 3200, y: 3200}}]},
    };
    client.renderer = {osrsClient: client};
    publishMinimapView(client.renderer, new Map(), {x: playerX, z: 3200}, 0, angle,
        new Map(), {actors: new Map()}, 0, undefined, {});
    renderWidgetTreeGL(renderer, {contentType: 1338, spriteId: 1, spriteId2: 2, x: 0, y: 0, width: 100, height: 100},
        {client, manager, textures, minimapRenderer, hitRects: [], clip: {x0: 0, y0: 0, x1: 100, y1: 100}});
    return {client, click: minimapRenderer.clickGeometry, quads};
}

test("the widget projects tile centers and inverts rotation and zoom using the click mask", () => {
    const {client, click, quads} = drawMinimap({angle: Math.PI / 2, zoom: 8});
    assert.deepEqual(client.minimapGeometry.worldToMinimap(3200.5, 3200.5), [50, 50]);
    assert.deepEqual(client.minimapGeometry.worldToMinimap(3201.5, 3200.5), [50, 58]);
    assert.deepEqual(quads.find(args => args[0] === 0), [0, 47.5, 47.5, 5, 5]);
    assert.deepEqual(click.tileAt(50, 53.9), {x: 3200, y: 3200});
    assert.deepEqual(click.tileAt(50, 54.1), {x: 3201, y: 3200});
    assert.equal(click.tileAt(24, 50), undefined);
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
