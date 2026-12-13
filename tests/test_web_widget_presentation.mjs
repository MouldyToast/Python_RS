import assert from "node:assert/strict";
import test from "node:test";
import { WidgetsOverlay } from "../web/ui/devoverlay/WidgetsOverlay.js";
import { getUiRenderMetrics, setOsrsInterfaceScalingPercent } from "../web/ui/UiScale.js";
import { findWidgetAtPoint } from "../web/game/widgets/input/widgetClickInput.js";
import { WidgetManager } from "../web/widgets/WidgetManager.js";
import { WidgetActionRouter } from "../web/game/widgets/WidgetActionRouter.js";

test("the Captain's Log menu transmits its slot after its listener redraws the children", async () => {
    const uid = (935 << 16) | 7;
    const component = {uid};
    const widget = {uid: (935 << 16) | 60000, id: uid, childIndex: 12, groupId: 935, onOp: [8676], itemId: -1};
    const widgets = new Map([[uid, component], [widget.uid, widget]]);
    const manager = {
        root: {groupId: 161}, getWidgetByUid: id => widgets.get(id),
        isEffectivelyHidden: () => false, getWidgetOpMask: () => 1, getWidgetFlags: () => 0,
    };
    const client = {
        widgetManager: manager, clientState: {}, enqueueWidgetWork: work => work(),
        executeScriptListener: () => widgets.delete(widget.uid),
    };
    const sent = [];
    const router = new WidgetActionRouter(client, () => ({
        readyState: WebSocket.OPEN, send: message => sent.push(JSON.parse(message)),
    }));
    await router.handleWidgetAction(widget, 1);
    assert.deepEqual(sent, [{type: "widget_action", uid, slot: 12, op: 1}]);
});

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

test("mounted All Settings reaches the production overlay and captures modal input", async t => {
    const top = 161 << 16, target = top | 18, settings = 134 << 16;
    const gameframe = {uid: top, groupId: 161, parentUid: -1, type: 0, widthMode: 1, heightMode: 1};
    const mainModal = {uid: target, groupId: 161, parentUid: top, type: 0, rawWidth: 512, rawHeight: 334};
    const panel = {uid: settings, groupId: 134, parentUid: -1, type: 0, widthMode: 1, heightMode: 1,
        noClickThrough: true};
    const row = {uid: settings | 1, groupId: 134, parentUid: settings, type: 3, filled: true,
        rawWidth: 80, rawHeight: 20, color: 0x404040};
    const groups = new Map([[161, {widgets: new Map([[top, gameframe], [target, mainModal]])}],
        [134, {widgets: new Map([[settings, panel], [row.uid, row]])}]]);
    const manager = new WidgetManager({loadWidgetGroup: async id => groups.get(id)});
    setOsrsInterfaceScalingPercent(150);
    t.after(() => setOsrsInterfaceScalingPercent(100));
    const {width, height} = getUiRenderMetrics(1920, 1080, 1, true);
    assert.deepEqual([width, height], [1280, 720]);
    manager.resize(width, height);
    await manager.setRootInterface(161);
    await manager.openSubInterface(target, 134, 0);
    t.mock.method(globalThis, "setTimeout", () => 1);
    globalThis.window = {devicePixelRatio: 1};
    t.after(() => { delete globalThis.window; });
    const canvas = {hidden: false, clientWidth: 1920, clientHeight: 1080, dataset: {}, style: {},
        getBoundingClientRect: () => ({left: 0, top: 0})};
    const rendered = [];
    const overlay = new WidgetsOverlay(canvas, {}, {
        begin() {}, clip() {}, drawQuad(...args) { rendered.push(args); },
    }, {getFont() {}}, {}, {widgetManager: manager, clientState: {}});
    overlay.draw();
    assert.ok(overlay.hitRects.some(hit => hit.widget.uid === settings));
    assert.match(canvas.style.clipPath, /^path\(/);
    assert.equal(overlay.cssScale, 1.5);
    const hit = findWidgetAtPoint(overlay, {clientX: 100, clientY: 15}, widget => widget.uid === row.uid);
    assert.equal(hit?.uid, row.uid);
    assert.equal(getUiRenderMetrics(1000, 640, 1, true).height, 503);
    assert.ok(rendered.some(args => args[5] === row.color));
});
