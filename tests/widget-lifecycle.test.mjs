import { markVarTransmit, markStatTransmit, markInvTransmit } from "../web/game/TransmitCycles.js";
import assert from "node:assert/strict";
import test from "node:test";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { SCRIPT_LAYOUT, WidgetManager } from "../web/widgets/WidgetManager.js";
import { Cs2Vm } from "../web/rs/cs2/Cs2Vm.js";
import { Opcodes } from "../web/rs/cs2/Opcodes.js";
import { registerVarOps } from "../web/rs/cs2/handlers/VarOps.js";
import { registerLongOps } from "../web/rs/cs2/handlers/LongOps.js";
import { VarManager } from "../web/rs/config/vartype/VarManager.js";
import { decodeServerPacket } from "../web/network/packet/ServerBinaryDecoder.js";

const host = (161 << 16) | 16;
const child = 12 << 16;

async function fixture() {
    const manager = new WidgetManager({async loadWidgetGroup(groupId) {
        const root = {uid: groupId << 16, groupId, type: 0, parentUid: -1, widthMode: 1, heightMode: 1};
        const pane = {...root, uid: root.uid | 16, parentUid: root.uid};
        return {widgets: new Map([[root.uid, root], [pane.uid, pane]])};
    }});
    manager.resize(800, 600);
    await manager.setRootInterface(161);
    const calls = [];
    const client = new OsrsClient();
    client.widgetManager = manager;
    client.runWidgetListener = (widget, args) => calls.push(args[0]);
    client.initWidgetTransmitProcessor();
    return {manager, client, processor: client.widgetTransmitProcessor, calls};
}

function createChild(manager, parent, type, slot) {
    const vm = new Cs2Vm({widgetManager: manager});
    for (const value of [parent.uid, type, slot, 0]) vm.pushInt(value);
    vm.handlers.get(Opcodes.CC_CREATE)(vm.createHandlerContext(), 0);
    return vm.activeWidget;
}

test("non-fade open applies vars before scoped pre, lifecycle, post, initial transmit and hide", async () => {
    const {manager, processor, calls} = await fixture();
    const vars = new VarManager({load: () => ({baseVar: 5, startBit: 1, endBit: 1})});
    const vm = new Cs2Vm({varManager: vars, widgetManager: manager});
    const client = Object.assign(Object.create(OsrsClient.prototype), {
        widgetManager: manager, widgetTransmitProcessor: processor, cs2Vm: vm,
        prepareCs2Types() {}, startClientTickLoop() {},
        clientScripts: {isPrepared: () => false, prepareScripts: ids => new Map(ids.map(id => [id, {id}]))},
    });
    vm.run = (script, ints) => {
        assert.equal(vars.getVarp(5), 3);
        assert.equal(vm.activeWidget?.uid, script.id === 203 ? undefined : host);
        assert.equal(manager.groups.has(12), script.id !== 201);
        calls.push([script.id, ...ints]);
    };
    await manager.loadGroupForCs2Lookup(12);
    Object.assign(manager.getWidgetByUid(child), {onResize: [11], onSubChange: [12]});
    manager.onResizeListener = (_, widget) => {
        calls.push("resize");
        Object.assign(widget, {onVarTransmit: [301], varTransmitTriggers: [5]});
    };
    manager.onSubChangeListener = (_, widget) => { if (widget.groupId === 12) calls.push("change"); };
    const encoded = id => Buffer.from([105, 0, 0, 0, 0, 7, 0, 0, 0, id]).toString("base64");
    const {payload} = decodeServerPacket("if_open_sub", Uint8Array.of(0, 12, 0, 161, 0, 16, 128), {
        preScripts: [encoded(201)], postScripts: [encoded(202)], hiddenUids: [child],
        varps: {5: 1}, varbits: {4: 1},
    });
    const initial = processor.deps.executeScriptListener;
    processor.deps.executeScriptListener = (widget, args) => {
        assert.equal(manager.root.mountingSubInterface, true);
        assert.ok(!widget.hidden);
        initial(widget, args);
    };
    await client.handleWidgetPayload(payload);
    assert.ok(manager.getWidgetByUid(child).isHidden);
    await client.handleWidgetPayload({action: "run_script", scriptId: 203, args: [22]});
    assert.deepEqual(calls, [[201, 7], "resize", "change", [202, 7], 301, [203, 22]]);
});

test("per-widget cursors skip initial duplicates, catch hidden siblings up and deduplicate inventory refresh", async () => {
    const {manager, processor, client, calls} = await fixture();
    await manager.openSubInterface(host, 12, 0);
    const widget = manager.getWidgetByUid(child | 16);
    Object.assign(widget, {onVarTransmit: [1], varTransmitTriggers: [9], onStatTransmit: [2],
        statTransmitTriggers: [3], onInvTransmit: [4], invTransmitTriggers: [93]});
    markVarTransmit(client.transmitCycles, 9);
    await processor.triggerInitialVarTransmitForGroup(12);
    processor.processWidgetTransmits();
    await client.processScriptEvents();
    assert.deepEqual(calls, [1]);
    manager.setHidden(widget, true);
    markVarTransmit(client.transmitCycles, 9);
    markStatTransmit(client.transmitCycles, 3);
    markInvTransmit(client.transmitCycles, 93);
    processor.processWidgetTransmits();
    await client.processScriptEvents();
    assert.deepEqual(calls, [1]);
    manager.setHidden(widget, false);
    processor.processWidgetTransmits();
    await client.processScriptEvents();
    processor.processWidgetTransmits();
    await client.processScriptEvents();
    assert.deepEqual(calls, [1, 2, 1, 4]);
    for (let i = 0; i < 33; i++) markVarTransmit(client.transmitCycles, 7);
    processor.processWidgetTransmits();
    await client.processScriptEvents();
    assert.deepEqual(calls, [1, 2, 1, 4, 1, 4]);
});

test("gameframe transfers retain nested mounts, flags and listeners without replaying onLoad", async () => {
    const {manager} = await fixture();
    const bank = await manager.openSubInterface(host, 12, 0);
    const nested = await manager.openSubInterface(child, 15, 1);
    manager.setWidgetFlagsByKey(child, -1, 0, 3);
    const next = (164 << 16) | 16;
    manager.getWidgetByUid(child).onLoad = [555];
    manager.onLoadListener = () => assert.fail("retained mount reinitialized");
    await manager.setRootInterface(164, true, new Map([[host, next]]));
    assert.equal(manager.groups.get(12), bank);
    assert.equal(manager.groups.get(15), nested);
    assert.equal(manager.getWidgetOpMask(manager.getWidgetByUid(child)), 3);
    assert.deepEqual([...manager.interfaceParents.keys()], [next, child]);
    await manager.closeSubInterface(next);
    assert.equal(manager.interfaceParents.size, 0);
    assert.equal(manager.getWidgetByUid(child), undefined);
});

test("cache 999 array construction, typed push, join and checked signed long operations", () => {
    const vm = new Cs2Vm({widgetManager: {beginBatch() {}, endBatch() {}}});
    const ops = new Map();
    registerVarOps(ops);
    registerLongOps(ops);
    vm.run({id: 1, instructions: [Opcodes.RETURN], intOperands: [0], stringOperands: [null], localIntCount: 0, localObjCount: 0});
    const ctx = vm.cachedHandlerContext;
    for (const value of [115, 0, -1]) vm.pushInt(value);
    ops.get(8022)(ctx);
    const array = vm.popString();
    for (const text of ["Tracking from", "Total XP"]) {
        vm.pushString(array);
        vm.pushString(text);
        vm.pushInt(2);
        ops.get(8024)(ctx);
    }
    vm.pushString(array);
    vm.pushString("|");
    ops.get(8019)(ctx);
    assert.equal(vm.popString(), "Tracking from|Total XP");
    for (const value of [105, 0, 5001]) vm.pushInt(value);
    assert.throws(() => ops.get(8022)(ctx), RangeError);
    vm.pushLong(12n);
    vm.pushLong(5n);
    ops.get(4038)(ctx);
    vm.pushLong(100n);
    ops.get(4039)(ctx);
    assert.equal(vm.popLong(), 700n);
    vm.pushLong(1n << 62n);
    vm.pushLong(2n);
    assert.throws(() => ops.get(4039)(ctx));
});

test("replacing or closing an in-flight group never resurrects its listeners", async () => {
    const {manager} = await fixture();
    const load = manager.loader.loadWidgetGroup;
    const pending = Promise.withResolvers();
    manager.loader.loadWidgetGroup = id => id === 12 ? pending.promise : load(id);
    const stale = manager.openSubInterface(host, 12, 0);
    await manager.openSubInterface(host, 15, 0);
    pending.resolve(await load(12));
    assert.equal(await stale, undefined);
    assert.equal(manager.interfaceParents.get(host).group, 15);
    const opening = manager.openSubInterface(host, 12, 0);
    await manager.closeSubInterface(host);
    assert.equal(await opening, undefined);
    assert.deepEqual([...manager.groups.keys()], [161]);
    assert.equal(manager.pendingInterfaceOpens.size, 0);
});

test("canvas resize reaches each mounted group and excludes lookup-only widgets", async () => {
    const {manager, calls} = await fixture();
    await manager.openSubInterface(host, 12, 0);
    await manager.loadGroupForCs2Lookup(90);
    for (const id of [161, 12, 90]) manager.getWidgetByUid(id << 16).onResize = [11];
    manager.onResizeListener = (_, widget) => calls.push(widget.groupId);
    manager.resize(1200, 700);
    await manager.triggerResize();
    assert.deepEqual(calls, [161, 12]);
});

test("a new page in a cached dialogue permits exactly one continuation", async () => {
    const {WidgetActionRouter} = await import("../web/game/widgets/WidgetActionRouter.js");
    const {manager, calls} = await fixture();
    const router = new WidgetActionRouter({widgetManager: manager, sendResumePauseButton: (...args) => calls.push(args)});
    let first;
    for (let i = 0; i < 2; i++) {
        await manager.openSubInterface(host, 229, 0);
        const uid = 229 << 16;
        const button = manager.getWidgetByUid(uid);
        first ??= button;
        assert.equal(button, first);
        manager.setWidgetFlagsByKey(uid, -1, 1, 0);
        await router.handleWidgetAction(button, 0);
        await router.handleWidgetAction(button, 0);
    }
    assert.deepEqual(calls, [[229 << 16, -1], [229 << 16, -1]]);
});

test("a CS2 read resolves pending mounted ancestors without laying out unrelated widgets", async () => {
    const {manager} = await fixture();
    await manager.openSubInterface(host, 12, 0);
    const vm = new Cs2Vm({widgetManager: manager});
    const target = manager.getWidgetByUid(child | 16);
    const other = createChild(manager, manager.getWidgetByUid(161 << 16), 3, 0);
    manager.layoutRoot = () => assert.fail("getter ran a full layout");
    const {ICONST, IF_SETSIZE, IF_GETWIDTH, RETURN} = Opcodes;
    vm.run({id: -1, stringOperands: [], localIntCount: 0, localObjCount: 0, localLongCount: 0,
        instructions: [ICONST, ICONST, ICONST, ICONST, ICONST, IF_SETSIZE, ICONST, IF_GETWIDTH, RETURN],
        intOperands: [320, 180, 0, 0, host, 0, target.uid, 0, 0]});
    assert.equal(vm.popInt(), 320);
    assert.equal(other.isLayoutValid, false);
    manager.validateAllLayouts();
    assert.equal(target.height, 180);
    assert.equal(other.isLayoutValid, true);
    assert.equal(manager.dirtyLayoutWidgets.size, 0);
});

test("batch round trips restore a read and deleted children leave no pending work", async () => {
    const {manager} = await fixture();
    const parent = manager.getWidgetByUid(host);
    const row = createChild(manager, parent, 3, 0);
    Object.assign(row, {rawWidth: 50, xPositionMode: 2});
    manager.validateAllLayouts();
    manager.consumeAllRootDirty();
    manager.beginBatch();
    const resize = width => {
        manager.beforeScriptLayoutChange(parent);
        parent.rawWidth = width;
        manager.invalidateWidget(parent, SCRIPT_LAYOUT);
    };
    resize(100);
    manager.ensureLayout(row);
    assert.equal(row.x, 650);
    resize(undefined);
    manager.endBatch();
    assert.equal(row.x, 750);
    assert.equal(manager.globalDirty, false);
    manager.beginBatch();
    manager.invalidateWidget(row);
    manager.deleteAllChildren(parent);
    manager.endBatch();
    assert.equal(manager.getWidgetByUid(row.uid), undefined);
    assert.equal(manager.dirtyLayoutWidgets.size, 0);
    assert.equal(manager.pendingInvalidations.size, 0);
});

test("identical dynamic rebuilds transfer hits while changed content damages the owning root", async () => {
    const {manager} = await fixture();
    const parent = manager.getWidgetByUid(host);
    const old = createChild(manager, parent, 4, 0);
    manager.validateAllLayouts();
    old.rootIndex = manager.registerRootWidget(parent);
    manager.consumeAllRootDirty();
    const hit = {widget: old};
    for (const text of [undefined, "changed"]) {
        manager.beginChildRebuild(parent);
        manager.deleteAllChildren(parent);
        const next = createChild(manager, parent, 4, 0);
        if (text) next.text = text;
        manager.validateAllLayouts();
        manager.flushChildRebuilds(new Map([[hit.widget, hit]]));
        if (!text) {
            assert.equal(hit.widget, next);
            assert.equal(manager.dirtyRoots.size, 0);
        } else assert.deepEqual([...manager.dirtyRoots], [parent.rootIndex]);
    }
});

test("rebuilt children damage both clipped boxes and render-only changes preserve layout", async () => {
    const {manager} = await fixture();
    const parent = manager.getWidgetByUid(host);
    const old = createChild(manager, parent, 3, 0);
    Object.assign(old, {rawWidth: 40, rawHeight: 20});
    manager.validateAllLayouts();
    old.rootIndex = manager.registerRootWidget(parent);
    manager.consumeAllRootDirty();
    manager.invalidateWidgetContent(old);
    assert.ok(manager.preciseDirtyWidgets.has(old));
    assert.equal(old.isLayoutValid, true);
    const box = {x0: 0, y0: 0, x1: 40, y1: 20};
    manager.beginChildRebuild(parent);
    manager.deleteAllChildren(parent);
    const next = createChild(manager, parent, 3, 0);
    Object.assign(next, {rawX: 780, rawWidth: 40, rawHeight: 20});
    manager.validateAllLayouts();
    manager.flushChildRebuilds(new Map([[old, box], [parent, {x: 0, y: 0, x0: 0, y0: 0, x1: 800, y1: 600}]]));
    assert.deepEqual(manager.preciseDirtyRects, [box, {x0: 780, y0: 0, x1: 800, y1: 20}]);
    assert.equal(manager.preciseDirtyWidgets.size, 0);
    assert.equal(manager.isAnyRootDirty(), false);
});

test("a failed script ends its batch and a subsequent read clamps the changed scroll area", async () => {
    const {manager} = await fixture();
    const vm = new Cs2Vm({widgetManager: manager});
    const pane = vm.activeWidget = manager.getWidgetByUid(host);
    Object.assign(pane, {scrollHeight: 900, scrollY: 260});
    const {ICONST, CC_SETSCROLLSIZE, CC_GETSCROLLY, RETURN} = Opcodes;
    const script = {id: -1, localIntCount: 0, localObjCount: 0, localLongCount: 0, stringOperands: [],
        instructions: [ICONST, ICONST, CC_SETSCROLLSIZE, -999], intOperands: [800, 680, 0, 0]};
    assert.throws(() => vm.run(script), /opcode -999/);
    assert.equal(manager.batchDepth, 0);
    assert.equal(manager.pendingInvalidations.size, 0);
    vm.run({...script, instructions: [CC_GETSCROLLY, RETURN]});
    assert.equal(vm.popInt(), 80);
});

test("CS2 reuses stacks and clears pooled locals across invokes, aborts and later events", async () => {
    const {manager} = await fixture();
    const {ICONST, SCONST, LCONST, INVOKE, ILOAD, OLOAD, LLOAD, RETURN} = Opcodes;
    const callee = {
        id: 2, intArgCount: 2, objArgCount: 2, longArgCount: 1,
        localIntCount: 2, localObjCount: 2, localLongCount: 1,
        instructions: [ILOAD, OLOAD, ILOAD, OLOAD, LLOAD, RETURN], intOperands: [0, 0, 1, 1, 0, 0],
        stringOperands: [],
    };
    const vm = new Cs2Vm({widgetManager: manager, loadScript: () => callee});
    const caller = {
        id: 1, localIntCount: 2, localObjCount: 2, localLongCount: 0,
        instructions: [ICONST, ICONST, SCONST, SCONST, LCONST, INVOKE, ICONST, RETURN],
        intOperands: [17, 42, 0, 0, 0, 2, 9, 0], stringOperands: [null, null, "a", "b"],
        longOperands: [0n, 0n, 0n, 0n, -9n],
    };
    const {intStack, stringStack, longStack} = vm;
    vm.run(caller);
    assert.deepEqual([vm.popInt(), vm.popInt(), vm.popInt()], [9, 42, 17]);
    assert.deepEqual([vm.popString(), vm.popString(), vm.popLong()], ["b", "a", -9n]);
    const ints = new Set(vm.localIntPool), objects = new Set(vm.localStringPool);
    assert.equal(ints.size, 2);
    assert.equal(objects.size, 2);
    callee.instructions = [-999];
    assert.throws(() => vm.run(caller, [99], ["stale"]), /opcode -999/);
    assert.deepEqual(vm.runningScriptIds(), []);
    assert.equal(manager.batchDepth, 0);
    vm.run({...caller, instructions: [ILOAD, OLOAD, RETURN], intOperands: [0, 0, 0]});
    assert.deepEqual([vm.popInt(), vm.popString()], [0, null]);
    assert.ok(vm.localIntPool.every(array => ints.has(array)));
    assert.ok(vm.localStringPool.every(array => objects.has(array)));
    assert.equal(vm.intStack, intStack);
    assert.equal(vm.stringStack, stringStack);
    assert.equal(vm.longStack, longStack);
    assert.throws(() => vm.popInt(), /underflow/);
    assert.throws(() => vm.run({...caller, instructions: [ICONST, Opcodes.JUMP], intOperands: [1, -2]}), /overflow/);
});

test("component slots follow nested layers through copy, replacement and unload", async () => {
    const {manager} = await fixture();
    await manager.loadGroupForCs2Lookup(12);
    const component = manager.getWidgetByUid(child);
    assert.equal(manager.groups.has(12), false);
    const pane = manager.getStaticChildrenByParentUid(child)[0];
    await manager.openSubInterface(host, 12, 0);
    assert.equal(manager.getWidgetByUid(child), component);
    assert.deepEqual(manager.getStaticChildrenByParentUid(child), [pane]);
    const vm = new Cs2Vm({widgetManager: manager});
    const run = (op, ...args) => {
        for (const value of args) vm.pushInt(value);
        vm.handlers.get(op)(vm.createHandlerContext(), 0);
        return vm.activeWidget;
    };
    const layer = run(Opcodes.CC_CREATE, child, 0, 4, 0);
    const row = run(Opcodes.CC_CREATECHILD, 4, 7);
    assert.equal(manager.findComponentChild(component, 7), row);
    assert.equal(run(Opcodes.CC_FIND, child, 7), row);
    assert.equal(vm.popInt(), 1);
    const copy = run(Opcodes.CC_COPY, child, 7, 9);
    assert.equal(layer.children[9], copy);
    assert.throws(() => run(Opcodes.CC_CREATE, child, 4, 7, 1), /Occupied/);
    assert.equal(manager.findComponentChild(component, 7), row);
    const replacement = run(Opcodes.CC_CREATE, child, 4, 7, 0);
    assert.equal(manager.getWidgetByUid(row.uid), undefined);
    assert.equal(layer.children[7], null);
    assert.equal(manager.findComponentChild(component, 7), replacement);
    manager.registerRootWidget(manager.getWidgetByUid(host));
    manager.consumeAllRootDirty();
    manager.invalidateWidgetRender(copy);
    assert.deepEqual([...manager.dirtyRoots], [0]);
    run(Opcodes.CC_FIND, child, 4);
    run(Opcodes.CC_DELETE);
    assert.equal(manager.findComponentChild(component, 9), undefined);
    assert.equal(manager.getWidgetByUid(copy.uid), undefined);
    await manager.closeSubInterface(host);
    assert.equal(manager.getWidgetByUid(replacement.uid), undefined);
    assert.equal(manager.ccByComponent.has(child), false);
    assert.deepEqual(manager.getStaticChildrenByParentUid(child), []);
    assert.deepEqual(manager.getAllGroupRoots(12), []);
    await manager.openSubInterface(host, 12, 0);
    assert.notEqual(manager.getWidgetByUid(child), component);
    assert.equal(manager.findComponentChild(component, 7), undefined);
    assert.equal(manager.getStaticChildrenByParentUid(child).length, 1);
});

test("chat listener and operation changes invalidate interaction only, even with a registered root", async () => {
    const {manager} = await fixture();
    const vm = new Cs2Vm({widgetManager: manager});
    const ctx = vm.createHandlerContext();
    const widget = vm.activeWidget = manager.getWidgetByUid(host);
    manager.registerRootWidget(widget);
    manager.consumeAllRootDirty();
    widget.__interactionSnapshot = {};
    vm.pushInt(663);
    vm.pushString("");
    vm.handlers.get(Opcodes.CC_SETONCHATTRANSMIT)(ctx, 0);
    assert.equal(widget.__interactionSnapshot, undefined);
    assert.deepEqual(widget.onChatTransmit, [663]);
    vm.pushInt(1);
    vm.pushString("Examine");
    vm.handlers.get(Opcodes.CC_SETOP)(ctx, 0);
    assert.deepEqual(widget.actions, ["Examine"]);
    vm.pushInt(host);
    vm.handlers.get(Opcodes.IF_CLEAROPS)(ctx);
    assert.equal(widget.__interactionRevision, 3);
    assert.deepEqual(widget.actions, []);
    assert.equal(manager.isAnyRootDirty(), false);
    assert.equal(manager.preciseDirtyWidgets.size, 0);
    assert.equal(manager.dirtyLayoutWidgets.size, 0);
    vm.pushString("Changed");
    vm.handlers.get(Opcodes.CC_SETTEXT)(ctx, 0);
    assert.deepEqual([...manager.dirtyRoots], [0]);
    manager.consumeAllRootDirty();
    manager.invalidateWidgetRender({uid: 1, parentUid: -1, groupId: 0});
    assert.equal(manager.isAnyRootDirty(), false);
});

test("collection is inert until timers, deferred events and transmits drain in FIFO order", async () => {
    const {manager, processor, client, calls} = await fixture();
    const widget = manager.getWidgetByUid(host);
    Object.assign(widget, {onTimer: [1], onChatTransmit: [4], onStatTransmit: [5]});
    manager.updateTimerWidget(widget);
    client.addGameMessage("first");
    markStatTransmit(client.transmitCycles, 3);
    processor.processWidgetTransmits();
    client.queueScriptEvent({widget, args: [2]}, 2);
    client.queueScriptEvent({widget, args: [3]}, 2);
    await processor.processWidgetTimers();
    assert.deepEqual(calls, []);
    await client.processScriptEvents();
    assert.deepEqual(calls, [1, 2, 3, 4, 5]);
    client.runWidgetListener = (_, args) => {
        calls.push(args[0]);
        widget.onChatTransmit = [6];
    };
    client.addGameMessage("replaced by timer");
    await client.flushWidgetEvents();
    assert.deepEqual(calls, [1, 2, 3, 4, 5, 1]);
    await processor.processWidgetTimers();
    widget.onTimer = [1];
    await client.processScriptEvents();
    assert.deepEqual(calls, [1, 2, 3, 4, 5, 1]);
});

test("timer paths follow dynamic registration, visibility, alternate mounts, close and reopen", async () => {
    const {manager} = await fixture();
    await manager.openSubInterface(host, 12, 0);
    const parent = manager.getWidgetByUid(child);
    const timer = createChild(manager, parent, 4, 0);
    const vm = new Cs2Vm({widgetManager: manager});
    function setTimer(id) {
        vm.pushInt(id);
        vm.pushString("");
        vm.setEventHandler(timer, "onTimer");
    }
    assert.deepEqual(manager.getActiveTimerWidgets(), []);
    setTimer(77);
    const paths = manager.getTimerWidgetPaths();
    assert.deepEqual(manager.getActiveTimerWidgets(), [timer]);
    manager.setHidden(parent, true);
    assert.deepEqual(manager.getActiveTimerWidgets(), []);
    manager.setHidden(parent, false);
    assert.equal(manager.getTimerWidgetPaths(), paths);
    const other = createChild(manager, manager.getWidgetByUid(161 << 16), 0, 1);
    await manager.openSubInterface(other.uid, 12, 0);
    manager.setHidden(other, true);
    assert.deepEqual(manager.getActiveTimerWidgets(), [timer]);
    await manager.closeSubInterface(host);
    assert.deepEqual(manager.getActiveTimerWidgets(), []);
    manager.setHidden(other, false);
    assert.deepEqual(manager.getActiveTimerWidgets(), [timer]);
    await manager.closeSubInterface(other.uid, false);
    assert.deepEqual(manager.getActiveTimerWidgets(), []);
    await manager.openSubInterface(host, 12, 0);
    assert.deepEqual(manager.getActiveTimerWidgets(), [timer]);
    setTimer(-1);
    assert.deepEqual(manager.getActiveTimerWidgets(), []);
    setTimer(78);
    manager.unregisterWidgetTree(timer);
    assert.deepEqual(manager.getActiveTimerWidgets(), []);
});

test("a suspended timer cannot run after hides, replacement, detachment, remount or session reset", async () => {
    for (const reason of ["hidden", "listener", "detached", "mount", "session", "none"]) {
        const {manager, client, processor, calls} = await fixture();
        const widget = manager.getWidgetByUid(host);
        widget.onTimer = [7];
        manager.updateTimerWidget(widget);
        delete client.runWidgetListener;
        const loading = Promise.withResolvers();
        client.clientScripts = {isPrepared: () => false, prepareScripts: () => loading.promise};
        client.cs2Vm = {runScriptEvent: event => calls.push(event.args[0])};
        await processor.processWidgetTimers();
        const drain = client.processScriptEvents();
        if (reason === "hidden") manager.setHidden(manager.getWidgetByUid(161 << 16), true);
        if (reason === "listener") widget.onTimer = [7];
        if (reason === "detached") manager.unregisterWidgetTree(widget);
        if (reason === "mount") manager.root.mountId = 99;
        if (reason === "session") {
            client.cs2Vm = undefined;
            client.resetWidgetSession();
            await manager.setRootInterface(161);
            client.queueScriptEvent({widget: manager.getWidgetByUid(host), args: [8]});
        }
        loading.resolve(new Map([[7, {}]]));
        await drain;
        assert.deepEqual(calls, reason === "none" ? [7] : [], reason);
        assert.equal(client.scriptEvents.length, reason === "session" ? 1 : 0);
        assert.equal(client.widgetListenerErrors.size, 0);
    }
});

test("resize, subchange and abort visit dynamic children before static siblings", async () => {
    const {manager, calls} = await fixture();
    const root = manager.getWidgetByUid(161 << 16);
    const dynamic = createChild(manager, root, 4, 0);
    for (const [i, widget] of [root, dynamic, manager.getWidgetByUid(host)].entries()) {
        Object.assign(widget, {onResize: [10 + i], onSubChange: [20 + i], onDialogAbort: [30 + i]});
    }
    manager.onResizeListener = manager.onSubChangeListener = id => calls.push(id);
    manager.onDialogAbortInvoker = widget => calls.push(widget.onDialogAbort[0]);
    await manager.triggerResize();
    await manager.triggerOnSubChange();
    await manager.triggerOnDialogAbort();
    assert.deepEqual(calls, [10, 11, 12, 20, 21, 22, 30, 31, 32]);
});
