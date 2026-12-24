import { computeWidgetRoots } from "../web/widgets/gl/widgetsOverlayFactory.js";
import assert from "node:assert/strict";
import test from "node:test";
import { WidgetsOverlay } from "../web/ui/devoverlay/WidgetsOverlay.js";
import { getUiRenderMetrics, setOsrsInterfaceScalingPercent } from "../web/ui/UiScale.js";
import { findWidgetAtPoint, processWidgetClickInput } from "../web/game/widgets/input/widgetClickInput.js";
import { WidgetManager } from "../web/widgets/WidgetManager.js";
import { WidgetActionRouter } from "../web/game/widgets/WidgetActionRouter.js";
import { InputManager } from "../web/game/InputManager.js";
import { INVENTORY_GROUP_ID, MOUSEOVER_COMPONENT, OsrsClient } from "../web/game/OsrsClient.js";
import { processWidgetKeyboardInput } from "../web/game/widgets/input/widgetKeyboardInput.js";
import { WidgetInputController } from "../web/game/widgets/WidgetInputController.js";
import { Cs2Vm } from "../web/rs/cs2/Cs2Vm.js";
import { Opcodes } from "../web/rs/cs2/Opcodes.js";
import { registerWidgetOps } from "../web/rs/cs2/handlers/WidgetOps.js";
import { widgetEntriesToSimple } from "../web/ui/menu/MenuBridge.js";
import { deriveMenuEntriesForWidget } from "../web/widgets/menu/utils.js";
import { minMenuSnapshot } from "../web/rs/cs2/minimenu.js";

test("Summary XP keeps signed long totals and compares against the 24-skill cap", () => {
    const vm = new Cs2Vm({ widgetManager: { beginBatch() {}, endBatch() {} } });
    const { LCONST, ICONST, INT_TO_LONG, LONG_ADD, LSTORE, LLOAD, TOSTRING_LONG, IF_LCMPGE, RETURN } = Opcodes;
    const total = (base, xp) => {
        vm.run({
            id: 3310, localIntCount: 0, localObjCount: 0, localLongCount: 1,
            instructions: [LCONST, ICONST, INT_TO_LONG, LONG_ADD, LSTORE, LLOAD, TOSTRING_LONG,
                LLOAD, LCONST, IF_LCMPGE, ICONST, RETURN],
            intOperands: [0, xp, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0],
            longOperands: {0: base, 8: 4800000000n}, stringOperands: [],
        });
        return [vm.popString(), vm.intStackSize, vm.longStackSize];
    };
    assert.deepEqual(total(4600000000n, 200000000), ["4800000000", 0, 0]);
    assert.deepEqual(total(4800000000n, -1), ["4799999999", 1, 0]);
    assert.throws(() => total((1n << 63n) - 1n, 1), /RuntimeException/);
});

test("static and dynamic widget submenus keep sparse row numbers and clear with their actions", () => {
    const handlers = new Map();
    registerWidgetOps(handlers);
    const uid = (387 << 16) | 16;
    const worn = {uid, actions: ["Remove", "Boost", "Teleport"]};
    const held = {actions: ["Wear", "Teleports"]};
    const manager = {
        getWidgetByUid: id => id === uid ? worn : undefined,
        getWidgetFlags: () => 0, getWidgetOpMask: () => 7, invalidateWidgetRender() {},
    };
    function run(code, text, ...ints) {
        const vm = new Cs2Vm({widgetManager: manager});
        vm.activeWidget = held;
        for (const value of ints) vm.pushInt(value);
        vm.pushString(text);
        handlers.get(code)(vm.createHandlerContext(), 0);
        assert.equal(vm.intStackSize, 0);
    }
    run(1311, "Guild", 2, 1);
    run(2311, "Home", 3, 1, uid);
    run(2311, "Rimmington", 3, 2, uid);
    run(2311, "Prifddinas", 3, 10, uid);
    run(2311, "", 3, 1, uid);
    run(2311, "Missing", 3, 2, uid + 1);
    const entries = widgetEntriesToSimple(deriveMenuEntriesForWidget(manager, worn));
    assert.deepEqual(entries[2].subEntries.map(e => [e.option, e.op, e.opSubIndex]),
        [["Rimmington", 3, 2], ["Prifddinas", 3, 10]]);
    run(2307, "", uid);
    assert.deepEqual(worn.actions, []);
    assert.equal(worn.submenuActions, null);
    assert.equal(held.submenuActions[1][0], "Guild");
    run(1307, "");
    assert.equal(held.submenuActions, null);
});

test("a hidden run orb catches up once with the latest energy and resets on logout", async () => {
    const client = new OsrsClient();
    const orb = {groupId: 160, uid: (160 << 16) | 26, onMiscTransmit: [447], hidden: true};
    const group = {groupId: 160, widgets: new Map([[orb.uid, orb]])};
    const manager = {
        rootInterface: 160, root: {initialized: true}, groups: new Map([[160, group]]), interfaceParents: new Map(),
        getAllGroupRoots: () => [orb], getStaticChildrenByParentUid: () => [],
        getWidgetByUid: uid => group.widgets.get(uid), isEffectivelyHidden: () => orb.hidden,
        isAnyRootDirty: () => false, preciseDirtyWidgets: new Set(), childRebuilds: new Map(),
    };
    const updates = [];
    client.widgetManager = manager;
    manager.clear = () => {};
    client.runWidgetListener = () => updates.push(client.runEnergyUnits);
    client.initWidgetTransmitProcessor();
    const processor = client.widgetTransmitProcessor;
    for (const units of [3500, 4575]) {
        const bytes = Buffer.from([units >> 8, units & 255]).toString("base64");
        await client.applyServerPacket({type: "run_energy", bytes});
        processor.processWidgetTransmits();
        await client.processScriptEvents();
    }
    assert.deepEqual(updates, []);
    orb.hidden = false;
    manager.onWidgetsLoaded();
    processor.processWidgetTransmits();
    await client.processScriptEvents();
    processor.processWidgetTransmits();
    await client.processScriptEvents();
    assert.deepEqual(updates, [4575]);
    client.resetWidgetSession();
    assert.equal(client.runEnergyUnits, 10000);
    processor.processWidgetTransmits();
    await client.processScriptEvents();
    assert.deepEqual(updates, [4575]);
});

test("inventory mouseover restores its primary action on Shift release without pointer movement", async () => {
    const stage = new EventTarget();
    const keyboard = new EventTarget();
    const makeCanvas = () => Object.assign(new EventTarget(), {
        parentElement: stage, ownerDocument: {defaultView: keyboard},
        getBoundingClientRect: () => ({left: 0, top: 0}),
    });
    const inventory = {groupId: INVENTORY_GROUP_ID, uid: INVENTORY_GROUP_ID << 16,
        onKeyDown: [1], onKeyUp: [2]};
    const shark = {
        groupId: INVENTORY_GROUP_ID, itemId: 385, opBase: "Shark",
        actions: [null, "Eat", null, null, null, null, "Drop"], onOp: [1],
    };
    const mouseover = {uid: MOUSEOVER_COMPONENT, onTimer: [4725]};
    const manager = {
        root: {groupId: 161, initialized: true},
        groups: new Map([[INVENTORY_GROUP_ID, {widgets: new Map([[inventory.uid, inventory]])}]]),
        getAllGroupRoots: group => group === INVENTORY_GROUP_ID ? [inventory] : [],
        getWidgetByUid: uid => uid === MOUSEOVER_COMPONENT ? mouseover : uid === inventory.uid ? inventory : undefined,
        getWidgetOpMask: () => 0, getWidgetFlags: () => 0, isEffectivelyHidden: () => false,
        isAnyRootDirty: () => false, preciseDirtyWidgets: new Set(), childRebuilds: new Map(),
        invalidateWidgetRender: widget => invalidated.push(widget),
    };
    const client = Object.assign(Object.create(OsrsClient.prototype), {
        widgetManager: manager, clientState: {shiftClickDrop: true},
        cs2Types: {objTypeLoader: {load: () => ({getShiftClickIndex: () => 4})}},
        widgetPacketQueue: Promise.resolve(),
        executeScriptListener(widget, args, event, scripts, type) {
            keys.push([type, event.keyTyped, event.keyPressed]);
            // Cache scripts can change the actions themselves while Shift is held.
            shark.actions[1] = type === "onKeyDown" ? "Drop" : "Eat";
        },
    });
    const keys = [];
    const options = [];
    const invalidated = [];
    manager.isTimerWidgetActive = () => true;
    client.runWidgetListener = () => options.push(minMenuSnapshot(client).option);
    client.initWidgetTransmitProcessor();
    const input = new InputManager(makeCanvas(), client, () => null, () => true, () => false,
        () => client.runMouseFollowingTimers());
    client.worldRenderer = {inputManager: input};
    input.onShiftChanged = () => client.onShiftChanged();
    new WidgetInputController(client, {
        canvas: makeCanvas(), hitRects: [{widget: shark, x0: 0, y0: 0, x1: 32, y1: 32}],
    }, () => null, input);

    keyboard.addEventListener("keydown", event => {
        const events = input.keyDown(event);
        client.enqueueWidgetWork(() => processWidgetKeyboardInput(client, events));
    });
    stage.dispatchEvent(Object.assign(new Event("pointermove"), {clientX: 10, clientY: 10, shiftKey: false}));
    const pointer = input.pointer;
    await client.mouseFollowingTimerWork;
    keyboard.dispatchEvent(Object.assign(new Event("keydown"), {key: "Shift", keyCode: 16, shiftKey: true}));
    await client.mouseFollowingTimerWork;
    keyboard.dispatchEvent(Object.assign(new Event("keyup"), {key: "Shift", shiftKey: false}));
    await client.mouseFollowingTimerWork;

    assert.deepEqual(keys, [["onKeyDown", 81, 0], ["onKeyUp", 81, 0]]);
    assert.equal(input.pointer, pointer);
    assert.deepEqual(options, ["Eat", "Drop", "Eat"]);
    assert.deepEqual(invalidated, [inventory, inventory]);

    keyboard.dispatchEvent(Object.assign(new Event("keydown"), {key: "Shift", keyCode: 16, shiftKey: true}));
    await client.mouseFollowingTimerWork;
    keyboard.dispatchEvent(new Event("blur"));
    await client.mouseFollowingTimerWork;
    assert.deepEqual(options.slice(-2), ["Drop", "Eat"]);
});


test("chatmenu runs script 58 and sends only one enabled choice per prompt", async () => {
    const uid = (219 << 16) | 1;
    const manager = new WidgetManager();
    manager.rootInterface = 161;
    manager.root = {groupId: 161};
    const scripts = [];
    const replies = [];
    const client = Object.assign(Object.create(OsrsClient.prototype), {
        widgetManager: manager,
        runClientScript: (...args) => scripts.push(args),
        sendResumePauseButton: (...args) => replies.push(args),
    });
    const args = ["Disable warnings?", "Yes.|No."];
    await client.handleWidgetPayload({action: "run_script", scriptId: 58, args});
    assert.deepEqual(scripts, [[58, args]]);

    const router = new WidgetActionRouter(client);
    const canvas = {getBoundingClientRect: () => ({left: 0, top: 0})};
    const click = widget => {
        const hitRects = [{widget, x0: 0, y0: 0, x1: 20, y1: 20}];
        const event = {button: 0, clientX: 5, clientY: 5};
        processWidgetClickInput({canvas, hitRects}, event, manager, (row, op) => router.handleWidgetAction(row, op));
    };
    const mount = () => {
        const row = {uid: uid + 32768, groupId: 219, id: uid, childIndex: 1, parentUid: uid};
        manager.activateGroup({groupId: 219, widgets: new Map([[uid, {uid}], [row.uid, row]])});
        return row;
    };
    const first = mount();
    click(first);
    assert.deepEqual(replies, []);
    manager.setWidgetFlagsByKey(uid, 1, 1, 0);
    click(first);
    click(first);
    const next = mount();
    click(first);
    click(next);
    assert.deepEqual(replies, [[uid, 1], [uid, 1]]);
});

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
        root: welcome, rootWidgets: [], beginFrame() {}, getWidgetFlagsVersion: () => 1,
        rootInterface: 378,
        interfaceParents: new Map(),
        preciseDirtyWidgets: new Set(), dirtyRoots: new Set(), preciseDirtyRects: [], childRebuilds: new Map(),
        isAnyRootDirty: () => false, validateAllLayouts() {}, flushChildRebuilds() {}, consumeAllRootDirty() {},
        getAllGroupRoots: () => [],
        getStaticChildrenByParentUid: () => [],
        getWidgetByUid: () => undefined,
    };
    const canvas = {hidden: true, clientWidth: 100, clientHeight: 100, dataset: {}, style: {}};
    const renderCanvas = {hidden: true, width: 100, height: 100};
    const client = {widgetManager: manager, clientState: {}};
    const renderer = {begin() { renderCanvas.pixels = manager.rootInterface; }};
    const overlay = new WidgetsOverlay(canvas, renderCanvas, renderer, {getFont() {}}, {}, client, computeWidgetRoots);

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
    }, {getFont() {}}, {}, {widgetManager: manager, clientState: {}}, computeWidgetRoots);
    overlay.draw();
    assert.ok(overlay.hitRects.some(hit => hit.widget.uid === settings));
    assert.match(canvas.style.clipPath, /^path\(/);
    assert.equal(overlay.cssScale, 1.5);
    const hit = findWidgetAtPoint(overlay, {clientX: 100, clientY: 15}, widget => widget.uid === row.uid);
    assert.equal(hit?.uid, row.uid);
    assert.equal(getUiRenderMetrics(1000, 640, 1, true).height, 503);
    assert.ok(rendered.some(args => args[5] === row.color));
});

test("a click before repaint uses the rebuilt row and leaves the old paint bounds intact", async () => {
    const root = {uid: 1 << 16, groupId: 1, parentUid: -1, type: 0, widthMode: 1, heightMode: 1};
    const manager = new WidgetManager({loadWidgetGroup: () => ({widgets: new Map([[root.uid, root]])})});
    manager.resize(300, 200);
    await manager.setRootInterface(1);
    const layer = manager.getWidgetByUid(root.uid);
    const vm = new Cs2Vm({widgetManager: manager});
    const row = () => {
        for (const value of [layer.uid, 4, 0, 0]) vm.pushInt(value);
        vm.handlers.get(Opcodes.CC_CREATE)(vm.createHandlerContext(), 0);
        return Object.assign(vm.activeWidget, {rawWidth: 100, rawHeight: 15});
    };
    const old = row();
    manager.validateAllLayouts();
    old.rootIndex = manager.registerRootWidget(layer);
    const overlay = {client: {widgetManager: manager}, canvas: {getBoundingClientRect: () => ({left: 0, top: 0})},
        hitRects: [layer, old].map(widget => ({widget, x0: 0, y0: 0, x1: widget.width, y1: widget.height}))};
    manager.beginChildRebuild(layer);
    manager.deleteAllChildren(layer);
    const next = row();
    const pick = () => findWidgetAtPoint(overlay, {clientX: 20, clientY: 8}, w => w.type === 4);
    assert.equal(pick(), next);
    next.hidden = true;
    assert.equal(pick(), undefined);
    assert.equal(overlay.hitRects[1].widget, old);
});

test("changing a listener refreshes canvas pointer capture without a GL redraw", async () => {
    const uid = (161 << 16) | 97;
    const pane = {uid, groupId: 161, parentUid: -1, type: 0, rawWidth: 100, rawHeight: 20};
    const manager = new WidgetManager({loadWidgetGroup: () => ({widgets: new Map([[uid, pane]])})});
    manager.resize(800, 600);
    await manager.setRootInterface(161);
    const client = Object.assign(Object.create(OsrsClient.prototype), {
        widgetManager: manager, widgetPacketQueue: Promise.resolve(),
        onWidgetRender: () => assert.fail("listener requested a redraw"),
    });
    const canvas = {style: {}};
    const overlay = new WidgetsOverlay(canvas, {}, {}, {}, {}, client, computeWidgetRoots);
    client.worldRenderer = {widgetsOverlay: overlay};
    overlay.cssScale = 1;
    const widget = manager.getWidgetByUid(uid);
    manager.registerRootWidget(widget);
    manager.consumeAllRootDirty();
    overlay.hitRects = [{widget, x0: 0, y0: 0, x1: 100, y1: 20}];
    const vm = new Cs2Vm({widgetManager: manager});
    vm.activeWidget = widget;
    const listen = id => client.enqueueWidgetWork(() => {
        vm.pushInt(id);
        vm.pushString("");
        vm.handlers.get(Opcodes.CC_SETONCLICK)(vm.createHandlerContext(), 0);
    });
    await listen(42);
    assert.match(canvas.style.clipPath, /^path\(/);
    await listen(-1);
    assert.equal(canvas.style.clipPath, "inset(100%)");
});
