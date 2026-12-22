import assert from "node:assert/strict";
import test from "node:test";
import { registerClientOps } from "../web/rs/cs2/handlers/ClientOps.js";
import { registerWidgetOps } from "../web/rs/cs2/handlers/WidgetOps.js";
import { deriveMenuEntriesForWidget } from "../web/widgets/menu/utils.js";
import { shouldTransmitAction } from "../web/widgets/WidgetFlags.js";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { WidgetActionRouter } from "../web/game/widgets/WidgetActionRouter.js";
import { completeWidgetDrag } from "../web/game/widgets/input/widgetReleaseInput.js";

test("count replies require a complete signed int string", () => {
    const handlers = new Map();
    registerClientOps(handlers);
    for (const [text, expected] of [["+15",15], ["-2147483648",-2147483648], ["2147483648",0],
        ["-2147483649",0], ["10k",0], [" 7",0], ["",0]]) {
        const answers = [];
        handlers.get(3104)({popString: () => text, context: {sendResumeCountDialog: n => answers.push(n)}});
        assert.deepEqual(answers, [expected]);
    }
});

test("bank Examine uses the eleventh op and target bits cannot grant it", () => {
    const handlers = new Map(), widget = {};
    registerWidgetOps(handlers);
    handlers.get(1300)({activeWidget: widget, popInt: () => 11, popString: () => "Examine",
        widgetManager: {invalidateWidgetRender() {}}}, 0);
    const manager = {getWidgetFlags: () => 1 << 11, getWidgetOpMask: () => 0};
    assert.deepEqual(deriveMenuEntriesForWidget(manager, widget), []);
    manager.getWidgetOpMask = () => 1 << 10;
    assert.equal(deriveMenuEntriesForWidget(manager, widget)[0].op, 11);
    assert.ok(shouldTransmitAction(0, 31, 1 << 31));
    assert.ok(!shouldTransmitAction(2, 32, 1));
});

test("a tab rebuilt by its own onOp must still represent the same mounted item", async () => {
    const id = 12 << 16 | 10, parent = {uid: id, children: []};
    const group = {mountId: 1}, sent = [];
    let widget, redraw;
    const manager = {root: {groupId: 161}, groups: new Map([[12,group]]),
        getWidgetByUid: uid => uid === id ? parent : uid === widget.uid ? widget : undefined,
        isEffectivelyHidden: () => false, getWidgetOpMask: () => 1, getWidgetFlags: () => 2};
    const client = {widgetManager: manager, enqueueWidgetWork: work => work(), executeScriptListener: () => redraw()};
    const router = new WidgetActionRouter(client, () => ({readyState: WebSocket.OPEN, send: s => sent.push(JSON.parse(s))}));
    for (const change of [{}, {itemId: 1511}, {mountId: 2}]) {
        widget = parent.children[11] = {id, uid: 800001, groupId: 12, childIndex: 11, onOp: [504], itemId: 995};
        redraw = () => {
            widget = parent.children[11] = {...widget, uid: 800002, ...change};
            if (change.mountId) group.mountId = change.mountId;
        };
        await router.handleWidgetAction(widget, 1);
    }
    assert.equal(sent.length, 1);
    assert.equal(sent[0].slot, 11);
    assert.equal(sent[0].itemId, 995);
});

test("drag snapshots both item ids before CS2 swaps the visual items", async () => {
    const id = 12 << 16 | 12;
    const widget = {uid: 1, id, groupId: 12, itemId: 995, childIndex: 43, itemQuantity: 10};
    const target = {...widget, uid: 2, itemId: 1511, childIndex: 57};
    const parent = {widget: {}, x: 0, y: 0};
    const manager = {root: {}, groups: new Map([[12,{mountId: 4}]]), getWidgetFlags: () => 1 << 20,
        isEffectivelyHidden: () => false, getWidgetByUid: uid => uid === 1 ? widget : target};
    const sent = [];
    const client = {widgetManager: manager, enqueueWidgetWork: work => work(), executeScriptListener(w, args, event) {
        assert.equal(event.dragTarget, target);
        [widget.itemId, target.itemId] = [target.itemId, widget.itemId];
    }};
    const drag = {widget, parent, click() {}, mountId: 4, itemId: 995, count: 10};
    const drop = () => completeWidgetDrag(client, drag, {x: 1, y: 2}, {}, parent, null, target, (...args) => sent.push(args));
    await drop();
    await drop();
    assert.deepEqual(sent, [[id, 43, 995, id, 57, 1511, 4]]);
});

test("the incinerator script sets a model sequence without restarting an unchanged one", () => {
    const handlers = new Map(), widget = {sequenceId: 7, modelFrame: 4, modelFrameCycle: 5};
    registerWidgetOps(handlers);
    const stack = [12, 42, 7], invalidated = [];
    const ctx = {activeWidget: widget, popInt: () => stack.pop(), widgetManager: {
        getWidgetByUid: uid => uid === 42 ? widget : undefined,
        invalidateWidgetRender: w => invalidated.push(w),
    }};
    handlers.get(1110)(ctx, 0);
    assert.equal(widget.modelFrame, 4);
    handlers.get(2110)(ctx);
    assert.deepEqual(widget, {sequenceId: 12, modelFrame: 0, modelFrameCycle: 0});
    assert.deepEqual(invalidated, [widget]);
    assert.deepEqual(stack, []);
});

test("a confirmation can clear its children in onOp before the original slot is sent", async () => {
    const id = 12 << 16 | 55, parent = {uid: id}, group = {mountId: 1}, sent = [];
    const widget = {id, uid: 800001, groupId: 12, childIndex: 9, itemId: 561, onOp: [1]};
    const manager = {root: {}, groups: new Map([[12, group]]), getWidgetByUid: uid =>
        uid === id ? parent : parent.children?.[9], isEffectivelyHidden: () => false,
        getWidgetOpMask: () => 1, getWidgetFlags: () => 0};
    const client = {widgetManager: manager, enqueueWidgetWork: work => work()};
    const router = new WidgetActionRouter(client, () => ({readyState: WebSocket.OPEN, send: s => sent.push(JSON.parse(s))}));
    for (const ran of [false, true]) {
        parent.children = {9: widget};
        client.executeScriptListener = () => {
            parent.children = null;
            return ran;
        };
        await router.handleWidgetAction(widget, 1);
    }
    assert.deepEqual(sent.map(m => [m.uid, m.slot, m.itemId]), [[id, 9, 561]]);
});

test("queued clicks resolve an identical rebuilt row only on the original mount", async () => {
    const id = 712 << 16 | 3, parent = {uid: id, children: []}, sent = [], invoked = [];
    const mounts = new Map([[629 << 16 | 43, {group: 712}]]);
    const manager = {root: {}, interfaceParents: mounts, getWidgetByUid: uid =>
        uid === id ? parent : parent.children[3]?.uid === uid ? parent.children[3] : undefined,
        isEffectivelyHidden: () => false, getWidgetOpMask: () => 1, getWidgetFlags: () => 0};
    const client = {widgetManager: manager, executeScriptListener: w => invoked.push(w.uid)};
    const router = new WidgetActionRouter(client, () => ({readyState: WebSocket.OPEN, send: s => sent.push(JSON.parse(s))}));
    for (const change of [{}, {actions: ["Another"]}, {onOp: [5]}, {itemId: 995}, {remount: true}]) {
        const row = parent.children[3] = {id, groupId: 712, childIndex: 3, uid: 1234,
            itemId: -1, actions: ["Quest List"], onOp: [1601]};
        client.enqueueWidgetWork = work => {
            parent.children[3] = {...row, uid: 5678, onOp: [1601], ...change};
            if (change.remount) mounts.set(629 << 16 | 43, {group: 712});
            return work();
        };
        await router.handleWidgetAction(row, 1);
    }
    assert.deepEqual(invoked, [5678]);
    assert.deepEqual(sent, [{type: "widget_action", uid: id, op: 1, slot: 3}]);
});

test("first modal layout includes the inventory transmit and size-check timer in the same tick", async () => {
    const root = {pendingModalLayout: true}, loop = {}, order = [];
    const client = Object.assign(Object.create(OsrsClient.prototype), {
        widgetManager: {root}, widgetTickLoop: loop,
        widgetTransmitProcessor: {
            async processWidgetTransmits() {
                assert.ok(root.pendingModalLayout);
                order.push("inventory");
            },
            async processWidgetTimers() {
                assert.ok(root.pendingModalLayout);
                order.push("size");
            },
        },
    });
    await client.flushWidgetEvents(loop);
    assert.deepEqual(order, ["inventory", "size"]);
    assert.equal(root.pendingModalLayout, false);
});
