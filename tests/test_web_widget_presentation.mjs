import assert from "node:assert/strict";
import test from "node:test";
import { WidgetsOverlay } from "../web/ui/devoverlay/WidgetsOverlay.js";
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
