import assert from "node:assert/strict";
import test from "node:test";
import { WidgetsOverlay } from "../web/ui/devoverlay/WidgetsOverlay.js";

test("the gameframe reveal waits for a draw and never exposes the welcome frame again", t => {
    let queued;
    Object.assign(globalThis, {
        window: {devicePixelRatio: 1},
        requestAnimationFrame(callback) { queued = callback; return 1; },
        cancelAnimationFrame() { queued = undefined; },
    });
    t.after(() => {
        delete globalThis.window;
        delete globalThis.requestAnimationFrame;
        delete globalThis.cancelAnimationFrame;
    });
    const welcome = {groupId: 378};
    const gameframe = {groupId: 161};
    const manager = {
        root: welcome,
        rootInterface: 378,
        interfaceParents: new Map(),
        preciseDirtyWidgets: new Set(),
        ensureLayout() {},
        getAllGroupRoots: () => [],
        getStaticChildrenByParentUid: () => [],
        getWidgetByUid: () => undefined,
    };
    const canvas = {hidden: true, clientWidth: 100, clientHeight: 100, dataset: {}, style: {}};
    const renderCanvas = {hidden: true, width: 100, height: 100};
    const client = {widgetManager: manager, clientState: {}};
    const renderer = {begin() { renderCanvas.pixels = manager.rootInterface; }};
    const overlay = new WidgetsOverlay(canvas, renderCanvas, renderer, {getFont() {}}, {}, client);

    const runFrame = () => {
        const frame = queued;
        queued = undefined;
        assert.ok(frame);
        frame();
    };

    overlay.setVisible(true);
    runFrame();
    assert.equal(renderCanvas.hidden, false);
    assert.equal(renderCanvas.pixels, 378);

    overlay.setVisible(false);
    assert.equal(renderCanvas.hidden, true);
    manager.root = gameframe;
    manager.rootInterface = 161;
    overlay.setVisible(true);
    assert.equal(renderCanvas.pixels, 378);
    assert.equal(renderCanvas.hidden, true, "the previous root is still painted");
    runFrame();
    assert.equal(renderCanvas.pixels, 161);
    assert.equal(renderCanvas.hidden, false);
});
