import assert from "node:assert/strict";
import test from "node:test";
import { ClientScriptLoader } from "../web/game/cs2/ClientScriptLoader.js";
import { OsrsClient } from "../web/game/OsrsClient.js";
import { triggeredOpPayload } from "../web/game/widgets/widgetActionPayload.js";
import { processWidgetShortcutInput } from "../web/game/widgets/input/widgetShortcutInput.js";
import { Cs2Vm, ExecutionState, ScriptArgMagic, EVENT_OPBASE } from "../web/rs/cs2/Cs2Vm.js";
import { Opcodes } from "../web/rs/cs2/Opcodes.js";
import { Script } from "../web/rs/cs2/Script.js";

const {
    ICONST, SCONST, LCONST, ILOAD, ISTORE, OLOAD, OSTORE, LLOAD, LSTORE, RETURN, INVOKE,
    SWITCH, JUMP, POP_INT, POP_LONG, CC_TRIGGEROP, CC_CALLONRESIZE, DEFINE_ARRAY, GET_ARRAY_INT,
    SET_ARRAY_INT, ARRAY_NEW, ARRAY_LENGTH, ARRAY_MAX_VALUE, ARRAY_FILL_SEQUENCE, ARRAY_SORT,
    ARRAY_FILL, ARRAY_COUNT_MATCHES, ENUM_GETINPUTS, ARRAY_JOIN,
} = Opcodes;

function script(id, instructions, intOperands, fields = {}) {
    return Object.assign(new Script(), {id, instructions, intOperands, ...fields});
}

function fixture(context = {}) {
    const widgetManager = {
        depth: 0,
        beginBatch() { this.depth++; },
        endBatch() { this.depth--; },
    };
    return new Cs2Vm({widgetManager, ...context});
}

test("local array references cross INVOKE and RETURN restores the caller's locals and switch table", () => {
    const child = script(2, [ICONST, ICONST, SET_ARRAY_INT, ICONST, DEFINE_ARRAY, RETURN],
        [0, 42, 0, 1, 115, 0], {objArgCount: 1, localObjCount: 1});
    const caller = script(1, [
        ICONST, DEFINE_ARRAY, OLOAD, INVOKE, ICONST, GET_ARRAY_INT, SWITCH, -1,
        ICONST, DEFINE_ARRAY, ICONST, SCONST, SET_ARRAY_INT, ICONST, GET_ARRAY_INT, RETURN,
    ], [1, 105, 0, 2, 0, 0, 0, 0, 1, (1 << 16) | 115, 0, 0, 1, 0, 1, 0], {
        localObjCount: 2, switches: [new Map([[42, 1]])], stringOperands: {11: "restored"},
    });
    const vm = fixture({loadScript: id => id === 2 ? child : caller});
    vm.run(caller);
    assert.equal(vm.popString(), "restored");
    assert.equal(vm.intStackSize, 0);
    assert.equal(vm.callStackDepth, 0);

    // Reuse a larger backing array without exposing its previous slot 1.
    assert.throws(() => vm.run(script(3, [ICONST, GET_ARRAY_INT], [0, 1], {localObjCount: 1})),
        /script 3 at instruction 1 .*Invalid CS2 object local/);
    assert.throws(() => vm.run(script(4, [ICONST, DEFINE_ARRAY], [5001, 105], {localObjCount: 1})),
        /Invalid CS2 array length/);
    assert.throws(() => vm.run(script(5, [ICONST, DEFINE_ARRAY, ICONST, GET_ARRAY_INT],
        [0, 105, 0, 0], {localObjCount: 1})), /Invalid CS2 array index/);
    assert.ok(vm.runScriptEvent({args: [1]}));
    assert.equal(vm.popString(), "restored");
});

test("empty arrays keep their value type and reserved capacity stays outside the logical length", () => {
    const vm = fixture();
    for (const type of [115, 105]) {
        vm.run(script(1, [ICONST, ICONST, ICONST, ARRAY_NEW, OSTORE, OLOAD, ARRAY_LENGTH,
            OLOAD, ARRAY_MAX_VALUE, RETURN], [type, 0, 8, 0, 0, 0, 0, 0, 0, 0], {localObjCount: 1}));
        assert.equal(type === 115 ? vm.popString() : vm.popInt(), type === 115 ? "" : -1);
        assert.equal(vm.popInt(), 0);
    }
});

test("menu_new array resize clears discarded entries and respects the CS2 size limit", () => {
    const vm = fixture();
    const resize = script(1, [OLOAD, ILOAD, Opcodes.ARRAY_RESIZE, RETURN], [0, 0, 0, 0],
        {localObjCount: 1, localIntCount: 1});
    vm.run(script(2, [ICONST, ICONST, ICONST, ARRAY_NEW, RETURN], [115, 2, 2, 0, 0]));
    const array = vm.popString();
    array.setAt(0, "keep");
    array.setAt(1, "drop");
    vm.run(resize, [1], [array]);
    assert.throws(() => array.getObject(1), /Invalid CS2 array index/);
    vm.run(resize, [3], [array]);
    assert.deepEqual(array.values, ["keep", "", ""]);
    for (const length of [-1, 5001]) assert.throws(() => vm.run(resize, [length], [array]), /Invalid CS2 array length/);
});

test("enum keys, paired sort, range fill and counting share the same CS2 arrays", () => {
    const vm = fixture({getEnumOverride: id => id === 10 ? {keys: [4, 2, 4, 1]} : undefined});
    vm.run(script(1, [
        ICONST, ICONST, ENUM_GETINPUTS, OSTORE, ICONST, DEFINE_ARRAY,
        OLOAD, ICONST, ICONST, ICONST, ARRAY_FILL_SEQUENCE, OLOAD, OLOAD, ARRAY_SORT,
        OLOAD, SCONST, ARRAY_JOIN, OLOAD, ICONST, ICONST, ICONST, ICONST, ARRAY_FILL,
        OLOAD, ICONST, ICONST, ICONST, ICONST, ARRAY_COUNT_MATCHES, RETURN,
    ], [
        105, 10, 0, 0, 4, (1 << 16) | 49,
        1, 0, 0, -1, 0, 0, 1, 0,
        1, 0, 0, 0, 7, 1, -1, 0, 0,
        0, 7, 0, -1, 0, 0, 0,
    ], {localObjCount: 2, stringOperands: {15: ","}}));
    assert.equal(vm.popString(), "3,1,2,0");
    assert.equal(vm.popInt(), 3);
});

test("long constants, locals and comparisons branch relative to the current instruction", () => {
    const vm = fixture();
    for (const [op, left, right] of [
        [Opcodes.IF_LCMPNE, 2n, 3n], [Opcodes.IF_LCMPEQ, 2n, 2n],
        [Opcodes.IF_LCMPLT, -2n, 1n], [Opcodes.IF_LCMPGT, 2n, -3n],
        [Opcodes.IF_LCMPLE, 0n, 0n], [Opcodes.IF_LCMPGE, -1n, -1n],
    ]) {
        vm.run(script(1, [LCONST, LSTORE, LLOAD, LCONST, op, -1, LLOAD, POP_LONG, RETURN],
            [0, 0, 0, 0, 1, 0, 0, 0, 0], {longOperands: {0: left, 3: right}, localLongCount: 1}));
        assert.equal(vm.longStackSize, 0);
    }
});

test("stack and instruction limits keep diagnostics and unwind the batch before the next run", () => {
    const recursive = script(2, [INVOKE], [2]);
    const vm = fixture({loadScript: () => recursive});
    for (const op of [ISTORE, OSTORE, LSTORE, POP_INT, POP_LONG]) {
        assert.throws(() => vm.run(script(1, [op], [0])), /script 1 at instruction 0 .*underflow/);
    }
    for (const op of [ILOAD, OLOAD, LLOAD]) {
        const loop = script(3, [op, JUMP], [0, -2], {localIntCount: 1, localObjCount: 1, localLongCount: 1});
        assert.throws(() => vm.run(loop), /script 3 at instruction 0 .*overflow/);
    }
    assert.throws(() => vm.run(recursive), /call stack overflow/);
    assert.throws(() => vm.run(recursive, [], [], 3), /exceeded 3 instructions/);
    assert.equal(vm.widgetManager.depth, 0);
    assert.deepEqual(vm.runningScriptIds(), []);
    assert.ok(vm.localIntPool.length <= Cs2Vm.MAX_POOL_SIZE);
    vm.run(script(4, [ICONST, ISTORE, ILOAD, RETURN], [23, 0, 0, 0], {localIntCount: 1}));
    assert.equal(vm.popInt(), 23);
});

test("a nested quiet stop unwinds callers and flushes queued resizes before operations once", () => {
    const actions = [];
    const widget = {uid: 10, onResize: [3], actions: [null, "Use"]};
    const child = script(2, [CC_CALLONRESIZE, CC_CALLONRESIZE, -1], [0, 1, 0]);
    const caller = script(1, [ICONST, CC_TRIGGEROP, INVOKE, -1], [2, 0, 2, 0]);
    const vm = fixture({
        loadScript: id => id === 2 ? child : script(3, [RETURN], [0]),
        onScriptPre(id) {
            if (id === 3) actions.push(["resize", vm.activeWidget.uid, vm.eventDepth]);
        },
        sendWidgetOp: (w, op) => actions.push(["op", w.uid, op]),
    });
    vm.activeWidget = widget;
    vm.dotWidget = {uid: 11};
    vm.run(caller);
    assert.deepEqual(actions, [["resize", 10, 1], ["op", 10, 2]]);
    assert.deepEqual(vm.runningScriptIds(), []);
    vm.run(script(4, [RETURN], [0]));
    assert.equal(actions.length, 2);
});

test("a cached context follows the current INVOKE frame and restores a nested event", () => {
    const root = {uid: 101, onLoad: [1, 42]}, dot = {uid: 102};
    const nested = {uid: 999, id: 501, fileId: -1, childIndex: 3,
        onOp: [3, ScriptArgMagic.WIDGET_ID, ScriptArgMagic.OP_INDEX, ScriptArgMagic.OP_SUBINDEX, EVENT_OPBASE]};
    const scripts = new Map([
        [1, script(1, [ILOAD, INVOKE, ILOAD, RETURN], [0, 2, 0, 0], {localIntCount: 1})],
        [2, script(2, [9000, ILOAD, RETURN], [0, 0, 0], {localIntCount: 1, intArgCount: 1})],
        [3, script(3, [9001, ILOAD, ILOAD, ILOAD, OLOAD, RETURN], [0, 0, 1, 2, 0, 0],
            {localIntCount: 3, localObjCount: 1})],
    ]);
    const trace = [];
    const vm = fixture({
        loadScript: id => scripts.get(id),
        onScriptPre(id, caller) { trace.push([id, caller?.intStackSize]); },
        onScriptFinished(id) { trace.push(-id); },
    });
    vm.handlers.set(9000, ctx => {
        assert.equal(ctx, vm.cachedHandlerContext);
        assert.notEqual(ctx, vm);
        assert.equal(ctx.cs2Vm, vm);
        assert.equal(vm.currentMaxOpcount, Cs2Vm.ONLOAD_MAX_OPCOUNT);
        ctx.setDotWidget(dot);
        const outer = ctx.eventContext;
        assert.equal(ctx.invokeEventHandler(nested, "onOp", {opIndex: 4, opSubIndex: 2, targetName: "Use"}), true);
        assert.equal(ctx.eventContext, outer);
        assert.equal(ctx.activeWidget, root);
        assert.equal(ctx.dotWidget, dot);
        assert.equal(ctx.currentScriptId, 2);
        assert.equal(ctx.currentPc, 0);
        assert.equal(vm.executionState, ExecutionState.RUNNING);
    });
    vm.handlers.set(9001, ctx => {
        assert.equal(ctx.currentScriptId, 3);
        assert.equal(ctx.dotWidget, nested);
        assert.equal(ctx.eventContext.componentIndex, 3);
        assert.equal(ctx.widgetManager.depth, 1);
    });
    vm.invokeEventHandler(root, "onLoad");
    assert.deepEqual(trace, [[1, undefined], [2, 1], [3, undefined], -3, -2, -1]);
    assert.deepEqual([...vm.intStack.slice(0, vm.intStackSize)], [501, 4, 2, 42, 42]);
    assert.equal(vm.popString(), "Use");
    assert.equal(vm.opcount, 13);
    assert.equal(vm.activeWidget, undefined);
    assert.equal(vm.dotWidget, undefined);
    const context = vm.cachedHandlerContext, queues = [vm.pendingResizeQueue, vm.pendingTriggerOpQueue];
    vm.context.varManager = {key: "replacement"};
    vm.run(script(4, [RETURN], [0]));
    assert.equal(vm.cachedHandlerContext, context);
    assert.equal(context.varManager.key, "replacement");
    assert.equal(vm.pendingResizeQueue, queues[0]);
    assert.equal(vm.pendingTriggerOpQueue, queues[1]);
    assert.equal(vm.opcount, 1);
});

test("failure unwinds INVOKE, drains resize, op and close before layout, then publishes unique vars", async () => {
    const trace = [];
    const widget = {uid: 3, onResize: [3], actions: ["Use"]};
    const vm = fixture({
        loadScript: id => id === 2 ? script(2, [9000, Opcodes.IF_CLOSE, -1], [0, 0, 0]) :
            script(3, [9001, RETURN], [0, 0]),
        sendWidgetOp(w, op) { trace.push(["send", w.uid, op]); },
        sendIfClose() { trace.push("close"); },
    });
    Object.assign(vm.widgetManager, {
        interfaceParents: new Map([[1, {type: 0}], [2, {type: 1}], [3, {type: 3}]]),
        meslayerContinueWidget: widget,
        async closeSubInterface(uid) { trace.push(["close", uid]); },
        invalidateWidgetRender(w) { trace.push(["invalidate", w.uid]); },
        endBatch() { trace.push(["layout", vm.isRunning()]); this.depth--; },
    });
    vm.onVarpChange = id => trace.push(["p", id, vm.widgetManager.depth]);
    vm.onVarcChange = id => trace.push(["c", id, vm.widgetManager.depth]);
    vm.handlers.set(9000, ctx => {
        vm.queueVarcChange(1);
        vm.queueVarpChange(2);
        ctx.queueTriggerOp(widget, 1);
        ctx.queueResize(widget);
        ctx.deferIfClose();
    });
    vm.handlers.set(9001, () => {
        trace.push(["resize", vm.eventDepth, vm.isRunning()]);
        vm.queueVarpChange(3);
        vm.queueVarpChange(2);
        vm.queueVarcChange(1);
    });
    await assert.rejects(vm.run(script(1, [INVOKE, -1], [2, 0])), /script 2 at instruction 2/);
    assert.deepEqual(trace, [["resize", 1, true], ["send", 3, 1], "close", ["close", 1], ["close", 3],
        ["invalidate", 3], ["layout", false], ["p", 2, 0], ["p", 3, 0], ["c", 1, 0]]);
    assert.equal(vm.widgetManager.meslayerContinueWidget, undefined);
    assert.equal(vm.executionState, ExecutionState.ABORTED);
    assert.deepEqual(vm.lastError.callStack.map(({scriptId, pc}) => [scriptId, pc]), [[1, 0], [2, 2]]);
    assert.equal(vm.eventDepth, 0);
    assert.deepEqual(vm.runningScriptIds(), []);
    trace.length = 0;
    vm.run(script(4, [RETURN], [0]));
    assert.deepEqual(trace, [["layout", false]]);
    assert.equal(vm.lastError, null);
    assert.equal(vm.executionState, ExecutionState.FINISHED);
});

test("JS5 op listeners complete inside the batch and cannot send after a remount or replacement", async () => {
    for (const change of ["none", "mount", "root", "listener", "widget", "load error"]) {
        let resolve, reject;
        const loaded = new Promise((ok, fail) => { resolve = ok; reject = fail; });
        const group = {mountId: 1}, widget = {uid: 333, groupId: 4, actions: ["Use"], onOp: [2]};
        const trace = [];
        const client = Object.create(OsrsClient.prototype);
        client.clientScripts = {isPrepared: () => false, prepareScripts: () => loaded};
        const vm = client.cs2Vm = fixture({
            executeScriptListener: client.executeScriptListener.bind(client),
            sendWidgetOp(w, op) { trace.push(["send", w.uid, op, vm.widgetManager.depth]); },
        });
        client.widgetManager = Object.assign(vm.widgetManager, {groups: new Map([[4, group]]), getWidgetByUid: () => widget});
        vm.handlers.set(9000, ctx => trace.push(["listener", ctx.eventContext.opIndex, ctx.currentScriptId]));
        const root = script(1, [ICONST, CC_TRIGGEROP, RETURN], [1, 0, 0]);
        const pending = vm.runScriptEvent({widget, args: [1]}, id => id === 1 ? root : undefined);
        assert.equal(vm.isRunning(), true);
        if (change === "root") vm.widgetManager.rootRequest = Symbol();
        if (change === "mount") group.mountId++;
        if (change === "listener") widget.onOp = [2];
        if (change === "widget") vm.widgetManager.getWidgetByUid = () => ({...widget});
        if (change === "load error") {
            reject(new Error("missing listener"));
            await assert.rejects(pending, /missing listener/);
            assert.equal(vm.executionState, ExecutionState.ABORTED);
        } else {
            resolve(new Map([[2, script(2, [9000, RETURN], [0, 0])]]));
            await pending;
        }
        assert.deepEqual(trace, change === "none" ? [["listener", 1, 2], ["send", 333, 1, 1]] : []);
        assert.equal(vm.isRunning(), false);
        assert.equal(vm.widgetManager.depth, 0);
        assert.equal(vm.activeWidget, undefined);
        assert.equal(vm.loadScript, undefined);
    }
});

test("triggered server operations use the parent component, slot, item and transmit mask", () => {
    const widgetId = (149 << 16) | 3;
    const child = {fileId: -1, uid: 777, id: widgetId, parentUid: 888, childIndex: 2,
        actions: ["Equip"], itemId: 123};
    assert.equal(triggeredOpPayload({}, child, 1), undefined);
    assert.deepEqual(triggeredOpPayload({getWidgetOpMask: w => w === child ? 1 : 0}, child, 1),
        {widgetId, groupId: 149, childId: 3, opId: 1, slot: 2, itemId: 123, option: "Equip"});
    const frame = {uid: widgetId, flags: 2};
    assert.equal(triggeredOpPayload({}, frame, 1).widgetId, widgetId);
    assert.equal(triggeredOpPayload({}, frame, 2), undefined);
});

test("component shortcuts target the dynamic layer while event arguments name the static component", () => {
    const vm = fixture();
    const widget = {uid: 999, id: 501, parentUid: 712, fileId: -1, hasKeyBindings: true,
        opKeys: [{keyChars: [13], keyCodes: [0], opIndex: 2}]};
    const manager = {groups: new Map([[1, {widgets: new Map([[999, widget]])}]]), isEffectivelyHidden: () => false};
    const sent = [];
    const press = () => processWidgetShortcutInput(manager, {key: "Escape", preventDefault() {}},
        (w, op) => sent.push([w.uid, op]), vm);
    vm.run(script(1, [ICONST, Opcodes.SETKEYINPUTMODE_COMPONENT, RETURN], [501, 0, 0]));
    press();
    assert.deepEqual(sent, []);
    vm.dotWidget = widget;
    vm.run(script(2, [Opcodes.SETKEYINPUTMODE_ACTIVECOMPONENT, RETURN], [1, 0]));
    assert.equal(vm.widgetKeyInputTarget, 712);
    press();
    assert.deepEqual(sent, [[999, 2]]);
});

test("client varps publish immediately outside scripts and once per ID after a script", () => {
    const changes = [];
    const client = new OsrsClient();
    client.widgetManager = {beginBatch() {}, endBatch() { changes.push("layout"); }};
    client.transmitCycles.changedVarps = new Proxy([], {
        set(target, index, id) { changes.push(id); return Reflect.set(target, index, id); },
    });
    client.initCs2({});
    const vm = client.cs2Vm;
    vm.varManager.setVarp(5, 10);
    vm.handlers.set(9000, ctx => {
        ctx.varManager.setVarp(6, 2);
        ctx.varManager.setVarp(7, 3);
        ctx.varManager.setVarp(6, 4);
        ctx.varManager.setVarcInt(8, 1);
        assert.deepEqual(changes, [5]);
        assert.equal(ctx.varManager.getVarp(6), 4);
        assert.deepEqual([...vm.pendingVarcChanges], [8]);
    });
    vm.run(script(1, [9000, RETURN], [0, 0]));
    assert.deepEqual(changes, [5, "layout", 6, 7]);
    assert.equal(vm.pendingVarcChanges.size, 0);
});

test("deferred resize recursion stops at depth ten and nested execution shares the budget", () => {
    const resize = script(2, [CC_CALLONRESIZE, RETURN], [0, 0]);
    const vm = fixture({loadScript: () => resize});
    const widget = {uid: 1, onResize: [2]};
    assert.throws(() => vm.invokeEventHandler(widget, "onResize"), /resize depth exceeded/);
    assert.equal(vm.eventDepth, 0);
    assert.equal(vm.executionState, ExecutionState.ABORTED);
    vm.activeWidget = widget;
    assert.throws(() => vm.run(resize, [], [], 3), /exceeded 3 instructions/);
    assert.equal(vm.widgetManager.depth, 0);
    assert.equal(vm.pendingResizeQueue.length, 0);
    vm.run(script(3, [RETURN], [0]));
    assert.equal(vm.lastError, null);
});

test("an explicitly blank Shift action can trigger its enabled item op once, a missing action cannot", () => {
    const uid = 149 << 16;
    const item = {uid: 999, id: uid, groupId: 149, fileId: -1, childIndex: 3, itemId: 385,
        actions: ["Drop", "Eat"], onOp: [2, ScriptArgMagic.OP_INDEX]};
    item.actions[6] = "";
    const packets = [], listeners = [];
    const client = Object.assign(Object.create(OsrsClient.prototype), {
        widgetManager: {beginBatch() {}, endBatch() {}, groups: new Map([[149, {mountId: 5}]]),
            getWidgetOpMask: w => w === item ? 1 << 6 : 0},
        sendWidgetAction(payload, mountId) { packets.push([payload.widgetId, payload.opId, payload.slot, payload.itemId, mountId]); },
    });
    client.initCs2({});
    const vm = client.cs2Vm;
    const listener = script(2, [ILOAD, 9000, RETURN], [0, 0, 0], {localIntCount: 1});
    vm.handlers.set(9000, ctx => { listeners.push(ctx.popInt()); });
    const trigger = script(1, [ICONST, CC_TRIGGEROP, RETURN], [7, 0, 0]);
    const run = () => vm.runScriptEvent({widget: item, args: [1]}, id => id === 1 ? trigger : listener);
    run();
    delete item.actions[6];
    run();
    item.actions[6] = "";
    client.widgetManager.getWidgetOpMask = () => 0;
    run();
    assert.deepEqual(listeners, [7, 7, 7]);
    assert.deepEqual(packets, [[uid, 7, 3, 385, 5]]);
});

test("JS5 concurrent reads share a failure, retry cleanly and never rescan resident INVOKEs", async () => {
    const reads = [];
    const loader = new ClientScriptLoader({async getArchive(id) {
        reads.push(id);
        if (reads.length === 1) throw new Error("JS5 unavailable");
        return new Map([[0, script(id, [INVOKE, RETURN], [id === 1 ? 2 : 1, 0])]]);
    }});
    loader.parse = (_, decoded) => decoded;
    const pending = loader.loadWithRetry(1);
    assert.equal(loader.loadWithRetry(1), pending);
    await assert.rejects(pending, /JS5 unavailable/);
    assert.equal(loader.pendingLoads.size, 0);
    assert.equal(loader.cache.size, 0);
    const pinned = await loader.prepareScripts([1]);
    assert.deepEqual([...pinned.keys()], [1, 2]);
    assert.deepEqual(reads, [1, 1, 2]);
    for (const value of pinned.values()) {
        Object.defineProperty(value, "instructions", {get() { assert.fail("rescanned a decoded script"); }});
    }
    assert.ok(loader.isPrepared(1));
    assert.equal(loader.load(1), pinned.get(1));
    for (let id = 3; id <= ClientScriptLoader.CACHE_CAPACITY + 1; id++) {
        loader.cacheClientScript(id, script(id, [RETURN], [0]));
    }
    assert.equal(loader.cache.size, ClientScriptLoader.CACHE_CAPACITY);
    assert.equal(loader.load(1), pinned.get(1));
    assert.equal(loader.cache.has(2), false);
    assert.equal(loader.isPrepared(1), false);
    assert.equal(pinned.get(2).id, 2);
    await loader.prepareScripts([1]);
    assert.deepEqual(reads, [1, 1, 2, 2]);
});
