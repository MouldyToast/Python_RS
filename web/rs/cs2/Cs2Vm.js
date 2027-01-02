// Adapted from TSPS 0f1cc4d6f. See web/LICENSE-cache-model-reader.
import { markWidgetInteractionDirty } from "../../widgets/WidgetInteraction.js";
import { Opcodes } from "./Opcodes.js";
import { ScriptEndSignal, endScript } from "./ScriptEnd.js";
import { createHandlerMap, ExecutionState } from "./handlers/index.js";

// TSPS bundles these cases as constants. Resolve the same names once for native ES modules.
const {
    ILOAD, ISTORE, OLOAD, OSTORE, LCONST, POP_LONG, LLOAD, LSTORE,
    IF_LCMPNE, IF_LCMPEQ, IF_LCMPLT, IF_LCMPGT, IF_LCMPLE, IF_LCMPGE,
    SWITCH, RETURN, INVOKE,
} = Opcodes;

export { ExecutionState };

export const ScriptArgMagic = Object.freeze({
    MOUSE_X: -2147483647,
    MOUSE_Y: -2147483646,
    WIDGET_ID: -2147483645,
    OP_INDEX: -2147483644,
    WIDGET_CHILD_INDEX: -2147483643,
    DRAG_TARGET_ID: -2147483642,
    DRAG_TARGET_CHILD_INDEX: -2147483641,
    KEY_TYPED: -2147483640,
    KEY_PRESSED: -2147483639,
    OP_SUBINDEX: -2147483638,
});

export const EVENT_OPBASE = "event_opbase";
function dynamicComponentId(widget) {
    return widget.id > 0 ? widget.id : widget.parentUid ?? -1;
}
const componentId = widget => widget?.fileId === -1 ? dynamicComponentId(widget) : widget?.uid ?? -1;
const EMPTY_LONGS = new BigInt64Array(0);

export class Cs2Error extends Error {
    constructor(message, scriptId, pc, opcode, callStack, cause) {
        super(`CS2 script ${scriptId} at instruction ${pc} (opcode ${opcode}): ${message}`, {cause});
        this.name = "Cs2Error";
        this.scriptId = scriptId;
        this.pc = pc;
        this.opcode = opcode;
        this.callStack = callStack;
    }
}

export function createScriptEvent(partial) {
    return {
        args: [], widget: null, mouseX: 0, mouseY: 0, opIndex: 0, dragTarget: null,
        keyTyped: 0, keyPressed: 0, targetName: "", type: 76, opSubIndex: 0,
        isInteractive: false, ...partial,
    };
}

export class Cs2Vm {
    static ONLOAD_MAX_OPCOUNT = 5000000;
    static MAX_OPCOUNT = 500000;
    static INITIAL_STACK_SIZE = 1000;
    static HANDLER_ARRAY_SIZE = 256;
    static MAX_POOL_SIZE = 16;
    static MAX_CALL_DEPTH = 50;

    constructor(context) {
        this.context = context;
        this.intStack = new Int32Array(Cs2Vm.INITIAL_STACK_SIZE);
        this.stringStack = new Array(Cs2Vm.INITIAL_STACK_SIZE);
        this.longStack = new BigInt64Array(Cs2Vm.INITIAL_STACK_SIZE);
        this.intStackSize = this.stringStackSize = this.longStackSize = 0;
        this.handlers = createHandlerMap();
        this.handlerArray = Array.from({length: Cs2Vm.HANDLER_ARRAY_SIZE}, (_, i) => this.handlers.get(i));
        this.callStack = [];
        this.callStackDepth = 0;
        this.localIntPool = [];
        this.localStringPool = [];
        this.executionState = ExecutionState.FINISHED;
        this.lastError = null;
        this.isExecuting = false;
        this.widgetKeyInputMode = 0;
        this.widgetKeyInputTarget = -1;
        this.eventDepth = 0;
        this.eventContext = {};
        this.pendingResizeQueue = [];
        this.pendingTriggerOpQueue = [];
        this.pendingVarpChanges = new Set();
        this.pendingVarcChanges = new Set();
        this.dbRowQuery = [];
        this.dbRowIndex = this.dbTableId = -1;
        this.publicChatMode = this.privateChatMode = this.tradeChatMode = this.chatTimestampMode = 0;
        this.messageFilter = "";
        this.renderSelf = true;
    }

    allocateFrameLocals(script) {
        const {localIntCount, localObjCount, localLongCount} = script;
        const localInts = this.localIntPool.at(-1)?.length >= localIntCount
            ? this.localIntPool.pop().fill(0, 0, localIntCount) : new Int32Array(localIntCount);
        const localStrings = this.localStringPool.at(-1)?.length >= localObjCount
            ? this.localStringPool.pop().fill(null, 0, localObjCount) : new Array(localObjCount).fill(null);
        const localLongs = localLongCount ? new BigInt64Array(localLongCount) : EMPTY_LONGS;
        return {script, pc: 0, localInts, localStrings, localLongs};
    }

    returnLocalArraysToPool({localInts, localStrings}) {
        if (this.localIntPool.length < Cs2Vm.MAX_POOL_SIZE) this.localIntPool.push(localInts);
        if (this.localStringPool.length < Cs2Vm.MAX_POOL_SIZE) this.localStringPool.push(localStrings);
    }

    get widgetManager() { return this.context.widgetManager; }
    get varManager() { return this.context.varManager; }
    runningScriptIds() {
        if (!this.currentFrame) return [];
        const ids = this.callStack.slice(0, this.callStackDepth).map(frame => frame.script.id);
        ids.push(this.currentFrame.script.id);
        return ids;
    }

    getClientClock() { return this.context.getClientClock?.() ?? 0; }
    get currentScriptId() { return this.currentFrame?.script.id; }

    setActiveWidget(widget) { this.activeWidget = widget; }
    setDotWidget(widget) { this.dotWidget = widget; }
    setDbRowQuery(rows) { this.dbRowQuery = rows; }
    setDbRowIndex(index) { this.dbRowIndex = index; }
    setDbTableId(id) { this.dbTableId = id; }

    createHandlerContext() {
        const vm = this;
        return {
            // Client services (including lazily installed type loaders) stay live.
            __proto__: vm.context,
            cs2Vm: vm,
            get intStack() { return vm.intStack; },
            get stringStack() { return vm.stringStack; },
            get intStackSize() { return vm.intStackSize; },
            set intStackSize(value) {
                if (value < 0) throw new RangeError("CS2 integer stack underflow");
                vm.intStackSize = value;
            },
            get stringStackSize() { return vm.stringStackSize; },
            set stringStackSize(value) {
                if (value < 0) throw new RangeError("CS2 object stack underflow");
                vm.stringStackSize = value;
            },
            pushInt: vm.pushInt.bind(vm),
            popInt: vm.popInt.bind(vm),
            pushString: vm.pushString.bind(vm),
            popString: vm.popString.bind(vm),
            pushLong: vm.pushLong.bind(vm),
            popLong: vm.popLong.bind(vm),
            getLocalString: vm.getLocalString.bind(vm),
            setLocalString: vm.setLocalString.bind(vm),
            get currentScriptId() { return vm.currentScriptId; },
            get currentPc() { return vm.currentPc; },
            get eventContext() { return vm.eventContext; },
            get activeWidget() { return vm.activeWidget; },
            get dotWidget() { return vm.dotWidget; },
            setActiveWidget: vm.setActiveWidget.bind(vm),
            setDotWidget: vm.setDotWidget.bind(vm),
            get canvasWidth() { return vm.widgetManager.canvasWidth; },
            get canvasHeight() { return vm.widgetManager.canvasHeight; },
            getClientClock: vm.getClientClock.bind(vm),
            loadEnum(id) { return vm.context.getEnumOverride?.(id) ?? vm.context.enumTypeLoader?.load(id); },
            queueResize: vm.queueResize.bind(vm),
            queueTriggerOp: vm.queueTriggerOp.bind(vm),
            forwardIfTriggerOpLocal: vm.forwardIfTriggerOpLocal.bind(vm),
            deferIfClose: vm.deferIfClose.bind(vm),
            invokeEventHandler: vm.invokeEventHandler.bind(vm),
            setEventHandler: vm.setEventHandler.bind(vm),
            setEventHandlerByUid: vm.setEventHandlerByUid.bind(vm),
            get dbRowQuery() { return vm.dbRowQuery; },
            get dbRowIndex() { return vm.dbRowIndex; },
            get dbTableId() { return vm.dbTableId; },
            setDbRowQuery: vm.setDbRowQuery.bind(vm),
            setDbRowIndex: vm.setDbRowIndex.bind(vm),
            setDbTableId: vm.setDbTableId.bind(vm),
            get renderSelf() { return vm.renderSelf; },
            set renderSelf(value) { vm.renderSelf = value; },
            get publicChatMode() { return vm.publicChatMode; },
            set publicChatMode(value) { vm.publicChatMode = value; },
            get privateChatMode() { return vm.privateChatMode; },
            set privateChatMode(value) { vm.privateChatMode = value; },
            get tradeChatMode() { return vm.tradeChatMode; },
            set tradeChatMode(value) { vm.tradeChatMode = value; },
            get chatTimestampMode() { return vm.chatTimestampMode; },
            set chatTimestampMode(value) { vm.chatTimestampMode = value; },
            get messageFilter() { return vm.messageFilter; },
            set messageFilter(value) { vm.messageFilter = value; },
        };
    }

    pushInt(value) {
        if (this.intStackSize >= this.intStack.length) throw new RangeError("CS2 integer stack overflow");
        this.intStack[this.intStackSize++] = value;
    }

    popInt() {
        if (this.intStackSize <= 0) throw new RangeError("CS2 integer stack underflow");
        return this.intStack[--this.intStackSize];
    }

    pushString(value) {
        if (this.stringStackSize >= this.stringStack.length) throw new RangeError("CS2 object stack overflow");
        this.stringStack[this.stringStackSize++] = value;
    }

    pushLong(value) {
        if (this.longStackSize >= this.longStack.length) throw new RangeError("CS2 long stack overflow");
        this.longStack[this.longStackSize++] = value;
    }

    popLong() {
        if (this.longStackSize <= 0) throw new RangeError("CS2 long stack underflow");
        return this.longStack[--this.longStackSize];
    }

    popString() {
        if (this.stringStackSize <= 0) throw new RangeError("CS2 object stack underflow");
        return this.stringStack[--this.stringStackSize];
    }

    // A pooled frame can have more capacity than this script declares.
    getLocalString(index) {
        if (index < 0 || index >= this.currentFrame.script.localObjCount) throw new RangeError("Invalid CS2 object local");
        return this.currentFrame.localStrings[index];
    }

    setLocalString(index, value) {
        if (index < 0 || index >= this.currentFrame.script.localObjCount) throw new RangeError("Invalid CS2 object local");
        this.currentFrame.localStrings[index] = value;
    }

    invokeEventHandler(widget, eventType, event = {}, loadScript = this.loadScript ?? this.context.loadScript) {
        const args = widget[eventType];
        if (!(args?.[0] > 0)) return false;
        // A JS5 tree contains INVOKEs but may omit a newly installed listener.
        // Use the client's normal mount and listener checks without requeuing the batch.
        if (this.context.executeScriptListener && (loadScript === this.context.loadScript || !loadScript?.(args[0]))) {
            return this.context.executeScriptListener(widget, args, event, undefined, eventType);
        }
        return this.runScriptEvent(createScriptEvent({...event, widget, eventType, args}), loadScript);
    }

    runScriptEvent(event, loadScript = this.loadScript ?? this.context.loadScript) {
        const [scriptId, ...args] = event.args ?? [];
        if (!Number.isInteger(scriptId) || scriptId <= 0) return false;
        const script = loadScript?.(scriptId);
        if (!script) return false;

        const values = {
            [ScriptArgMagic.MOUSE_X]: event.mouseX ?? 0,
            [ScriptArgMagic.MOUSE_Y]: event.mouseY ?? 0,
            [ScriptArgMagic.WIDGET_ID]: componentId(event.widget),
            [ScriptArgMagic.OP_INDEX]: event.opIndex ?? 0,
            [ScriptArgMagic.WIDGET_CHILD_INDEX]: event.widget?.childIndex ?? -1,
            [ScriptArgMagic.DRAG_TARGET_ID]: componentId(event.dragTarget),
            [ScriptArgMagic.DRAG_TARGET_CHILD_INDEX]: event.dragTarget?.childIndex ?? -1,
            [ScriptArgMagic.KEY_TYPED]: event.keyTyped ?? 0,
            [ScriptArgMagic.KEY_PRESSED]: event.keyPressed ?? 0,
            [ScriptArgMagic.OP_SUBINDEX]: event.opSubIndex ?? 0,
        };
        const intArgs = [], objectArgs = [];
        for (const arg of args) {
            if (typeof arg === "number") intArgs.push(values[arg] ?? arg);
            else objectArgs.push(arg === EVENT_OPBASE ? event.targetName ?? "" : arg);
        }

        const {activeWidget, dotWidget, eventDepth, eventContext, sourceScriptEvent} = this;
        const nested = this.executionState === ExecutionState.RUNNING;
        this.activeWidget = this.dotWidget = event.widget;
        this.eventDepth = event.depth ?? eventDepth;
        this.sourceScriptEvent = event;
        this.eventContext = {
            mouseX: event.mouseX ?? 0, mouseY: event.mouseY ?? 0, opIndex: event.opIndex ?? 0,
            opSubIndex: event.opSubIndex ?? 0, targetName: event.targetName ?? "", dragTarget: event.dragTarget,
            keyTyped: event.keyTyped ?? 0, keyPressed: event.keyPressed ?? 0,
            componentId: componentId(event.widget), componentIndex: event.widget?.childIndex ?? -1,
        };
        const restore = () => {
            this.activeWidget = activeWidget;
            this.dotWidget = dotWidget;
            this.eventDepth = eventDepth;
            this.eventContext = eventContext;
            this.sourceScriptEvent = sourceScriptEvent;
            if (nested && this.executionState === ExecutionState.FINISHED) this.executionState = ExecutionState.RUNNING;
        };
        let result;
        try {
            const limit = event.eventType === "onLoad" ? Cs2Vm.ONLOAD_MAX_OPCOUNT : Cs2Vm.MAX_OPCOUNT;
            result = this.execute(script, intArgs, objectArgs, limit, loadScript);
            return result instanceof Promise ? result.then(() => true).finally(restore) : true;
        } finally {
            if (!(result instanceof Promise)) restore();
        }
    }

    execute(script, intArgs = [], objectArgs = [], maxOpcount, loadScript = this.loadScript ?? this.context.loadScript) {
        if (this.executionState === ExecutionState.RUNNING) {
            return this.executeInternal(script, intArgs, objectArgs, EMPTY_LONGS, loadScript);
        }
        return this.run(script, intArgs, objectArgs, maxOpcount, EMPTY_LONGS, loadScript);
    }

    reset() {
        this.intStackSize = this.stringStackSize = this.longStackSize = 0;
        this.callStackDepth = this.opcount = 0;
        this.executionState = ExecutionState.RUNNING;
        this.lastError = null;
        this.pendingResizeQueue.length = this.pendingTriggerOpQueue.length = 0;
        this.pendingIfClose = false;
    }

    run(script, intArgs = [], objectArgs = [], maxOpcount = Cs2Vm.MAX_OPCOUNT, longArgs = EMPTY_LONGS,
        loadScript = this.context.loadScript) {
        this.reset();
        this.currentMaxOpcount = maxOpcount;
        this.isExecuting = true;
        const manager = this.widgetManager;
        const groups = manager.groups;
        this.rootRequest = manager.rootRequest;
        manager.beginBatch();
        const finish = () => {
            this.isExecuting = false;
            this.pendingResizeQueue.length = this.pendingTriggerOpQueue.length = 0;
            this.pendingIfClose = false;
            // clear() starts a new session with a fresh layout batch.
            if (manager.groups !== groups) {
                this.pendingVarpChanges.clear();
                this.pendingVarcChanges.clear();
                return;
            }
            try {
                manager.endBatch();
            } finally {
                this.processPendingVarChanges();
            }
        };
        let result;
        try {
            result = this.executeInternal(script, intArgs, objectArgs, longArgs, loadScript);
            if (result instanceof Promise) return result.finally(finish);
        } finally {
            if (!(result instanceof Promise)) finish();
        }
    }

    isRunning() { return this.isExecuting; }
    queueVarpChange(id) { this.pendingVarpChanges.add(id); }
    queueVarcChange(id) { this.pendingVarcChanges.add(id); }

    processPendingVarChanges() {
        try {
            if (this.onVarpChange) for (const id of this.pendingVarpChanges) this.onVarpChange(id);
            if (this.onVarcChange) for (const id of this.pendingVarcChanges) this.onVarcChange(id);
        } finally {
            this.pendingVarpChanges.clear();
            this.pendingVarcChanges.clear();
        }
    }

    forwardIfTriggerOpLocal() {
        const signature = this.popString();
        const args = new Array(signature.length);
        for (let i = signature.length - 1; i >= 0; i--) {
            args[i] = signature[i] === "i" ? this.popInt() : this.popString();
        }
        if (this.intStackSize < 3) throw new RangeError("CS2 integer stack underflow");
        this.intStackSize -= 3;
        const crc = this.intStack[this.intStackSize];
        const uid = this.intStack[this.intStackSize + 1];
        const slot = this.intStack[this.intStackSize + 2];
        const parent = this.widgetManager.getWidgetByUid(uid);
        const widget = slot === -1 ? parent : parent?.children?.[slot];
        if (!widget || !(this.widgetManager.getWidgetFlags(widget) & (1 << 23))) return;
        this.context.onIfTriggerOpLocal?.(uid, slot, widget.itemId ?? -1, crc, args);
    }

    queueTriggerOp(widget, opIndex) {
        if (!widget || opIndex < 1 || opIndex > 10) throw new Error("Invalid widget operation");
        this.pendingTriggerOpQueue.push({widget, opIndex});
    }

    queueResize(widget) {
        if (!widget) throw new Error("Invalid resize component");
        if (!widget.onResize?.length) endScript();
        if (this.eventDepth >= 10) throw new Error("CS2 widget resize depth exceeded");
        this.pendingResizeQueue.push({widget, depth: this.eventDepth + 1});
    }

    deferIfClose() { this.pendingIfClose = true; }

    performIfCloseNow() {
        this.context.sendIfClose?.();
        const manager = this.widgetManager;
        const parents = manager.interfaceParents?.entries();
        const resume = () => {
            while (manager.rootRequest === this.rootRequest) {
                const entry = parents?.next().value;
                if (!entry) {
                    if (manager.meslayerContinueWidget) {
                        manager.invalidateWidgetRender(manager.meslayerContinueWidget);
                        manager.meslayerContinueWidget = undefined;
                    }
                    return;
                }
                const [uid, parent] = entry;
                if (parent.type !== 0 && parent.type !== 3) continue;
                const result = manager.closeSubInterface(uid);
                if (result instanceof Promise) return result.then(resume);
            }
        };
        return resume();
    }

    flushDeferredActionsIfTopLevel() {
        if (this.callStackDepth || this.rootRequest !== this.widgetManager.rootRequest) return;
        if (!this.pendingResizeQueue.length && !this.pendingTriggerOpQueue.length && !this.pendingIfClose) return;
        this.executionState = ExecutionState.RUNNING;
        while (this.pendingResizeQueue.length || this.pendingTriggerOpQueue.length) {
            const entry = this.pendingResizeQueue.shift() ?? this.pendingTriggerOpQueue.shift();
            const {widget, depth, opIndex} = entry;
            const type = depth ? "onResize" : "onOp";
            const event = depth ? {depth} : {opIndex, opSubIndex: 0};
            const result = this.invokeEventHandler(widget, type, event);
            if (result instanceof Promise) {
                return result.then(ran => {
                    if (ran) this.sendTriggeredOp(entry);
                    return this.flushDeferredActionsIfTopLevel();
                });
            }
            this.sendTriggeredOp(entry);
        }
        if (this.pendingIfClose) {
            this.pendingIfClose = false;
            return this.performIfCloseNow();
        }
    }

    sendTriggeredOp({widget, opIndex}) {
        // Cache 2796 moves a Shift action's label to op 1 and writes "" at the
        // original index. The original op still goes through triggeredOpPayload's flag check.
        if (opIndex && widget.actions?.[opIndex - 1] != null && this.rootRequest === this.widgetManager.rootRequest) {
            this.context.sendWidgetOp?.(widget, opIndex);
        }
    }

    buildCallStack(script, pc) {
        const frames = this.callStack.slice(0, this.callStackDepth);
        frames.push({script, pc});
        return frames.map(frame => ({scriptId: frame.script.id, scriptName: frame.script.name ?? null, pc: frame.pc}));
    }

    createError(message, script, pc, opcode, cause) {
        return new Cs2Error(message, script.id, pc, opcode, this.buildCallStack(script, pc), cause);
    }

    executeInternal(script, intArgs, objectArgs, longArgs, loadScript) {
        const {currentFrame, currentPc, callStackDepth, loadScript: previousLoader} = this;
        this.loadScript = loadScript;
        let failure;
        try {
            this.executeInstructions(script, intArgs, objectArgs, longArgs, loadScript);
        } catch (error) {
            failure = error;
            this.lastError = error;
            this.executionState = ExecutionState.ABORTED;
        } finally {
            if (this.currentFrame && this.currentFrame !== currentFrame) this.returnLocalArraysToPool(this.currentFrame);
            while (this.callStackDepth > callStackDepth) this.returnLocalArraysToPool(this.callStack[--this.callStackDepth]);
            this.currentFrame = currentFrame;
            this.currentPc = currentPc;
        }
        // The loader and execution state belong to this entry until its last deferred listener returns.
        const state = this.executionState;
        const finish = error => {
            this.loadScript = previousLoader;
            if (failure || error) {
                this.lastError = failure ?? error;
                this.executionState = ExecutionState.ABORTED;
                throw this.lastError;
            }
            this.executionState = state;
        };
        if (state === ExecutionState.FINISHED || state === ExecutionState.ABORTED) {
            try {
                const result = this.flushDeferredActionsIfTopLevel();
                if (result instanceof Promise) return result.then(() => finish(), finish);
            } catch (error) {
                return finish(error);
            }
        }
        finish();
    }

    executeInstructions(script, intArgs, objectArgs, longArgs, loadScript) {
        const baseDepth = this.callStackDepth;
        const ctx = this.cachedHandlerContext ??= this.createHandlerContext();
        this.context.onScriptPre?.(script.id, undefined, intArgs, objectArgs);
        if (intArgs.length > script.localIntCount || objectArgs.length > script.localObjCount ||
            longArgs.length > (script.localLongCount ?? 0)) throw new RangeError("Too many CS2 arguments");
        let current = this.currentFrame = this.allocateFrameLocals(script);
        current.localInts.set(intArgs);
        current.localLongs.set(longArgs);
        for (let i = 0; i < objectArgs.length; i++) current.localStrings[i] = objectArgs[i];
        let {script: currentScript, localInts, localStrings, localLongs} = current;
        let {instructions, intOperands, stringOperands, longOperands, switches} = currentScript;
        const restoreCallerFrame = () => {
            this.context.onScriptFinished?.(currentScript.id);
            if (this.callStackDepth === baseDepth) return false;
            this.returnLocalArraysToPool(current);
            current = this.currentFrame = this.callStack[--this.callStackDepth];
            ({script: currentScript, localInts, localStrings, localLongs} = current);
            ({instructions, intOperands, stringOperands, longOperands, switches} = currentScript);
            return true;
        };
        for (let pc = 0; ++this.opcount <= this.currentMaxOpcount; pc++) {
            this.currentPc = pc;
            if (pc >= instructions.length || pc < 0) {
                throw this.createError(`left its instruction range at ${pc}`, currentScript, pc, -1);
            }
            const opcode = instructions[pc];
            const intOp = intOperands[pc];
            try {
                const stringOp = stringOperands[pc];
                switch (opcode) {
                    case ILOAD: this.pushInt(localInts[intOp]); break;
                    case ISTORE: localInts[intOp] = this.popInt(); break;
                    case OLOAD: this.pushString(localStrings[intOp]); break;
                    case OSTORE: localStrings[intOp] = this.popString(); break;
                    case LCONST: this.pushLong(longOperands[pc]); break;
                    case POP_LONG: this.popLong(); break;
                    case LLOAD: this.pushLong(localLongs[intOp]); break;
                    case LSTORE: localLongs[intOp] = this.popLong(); break;
                    case IF_LCMPNE: {
                        const right = this.popLong();
                        if (this.popLong() !== right) pc += intOp;
                        break;
                    }
                    case IF_LCMPEQ: {
                        const right = this.popLong();
                        if (this.popLong() === right) pc += intOp;
                        break;
                    }
                    case IF_LCMPLT: {
                        const right = this.popLong();
                        if (this.popLong() < right) pc += intOp;
                        break;
                    }
                    case IF_LCMPGT: {
                        const right = this.popLong();
                        if (this.popLong() > right) pc += intOp;
                        break;
                    }
                    case IF_LCMPLE: {
                        const right = this.popLong();
                        if (this.popLong() <= right) pc += intOp;
                        break;
                    }
                    case IF_LCMPGE: {
                        const right = this.popLong();
                        if (this.popLong() >= right) pc += intOp;
                        break;
                    }
                    case SWITCH: {
                        const key = this.popInt();
                        pc += switches?.[intOp]?.get(key) ?? 0;
                        break;
                    }
                    case RETURN:
                        this.executionState = ExecutionState.FINISHED;
                        break;
                    case INVOKE: {
                        const callee = loadScript(intOp);
                        if (!callee) throw new Error(`Missing callee ${intOp}`);
                        if (this.callStackDepth >= Cs2Vm.MAX_CALL_DEPTH) throw new Error("CS2 call stack overflow");
                        if (callee.intArgCount > this.intStackSize || callee.objArgCount > this.stringStackSize ||
                            callee.longArgCount > this.longStackSize) throw new RangeError("CS2 stack underflow");
                        if (callee.intArgCount > callee.localIntCount || callee.objArgCount > callee.localObjCount ||
                            callee.longArgCount > callee.localLongCount) throw new RangeError("Too many CS2 arguments");
                        this.context.onScriptPre?.(callee.id, this);
                        const next = this.allocateFrameLocals(callee);
                        for (let i = callee.intArgCount - 1; i >= 0; i--) next.localInts[i] = this.intStack[--this.intStackSize];
                        for (let i = callee.objArgCount - 1; i >= 0; i--) next.localStrings[i] = this.stringStack[--this.stringStackSize];
                        for (let i = callee.longArgCount - 1; i >= 0; i--) next.localLongs[i] = this.longStack[--this.longStackSize];
                        current.pc = pc;
                        this.callStack[this.callStackDepth++] = current;
                        current = this.currentFrame = next;
                        ({script: currentScript, localInts, localStrings, localLongs} = current);
                        ({instructions, intOperands, stringOperands, longOperands, switches} = currentScript);
                        pc = -1;
                        break;
                    }
                    default: {
                        const handler = opcode < Cs2Vm.HANDLER_ARRAY_SIZE ? this.handlerArray[opcode] : this.handlers.get(opcode);
                        if (!handler) throw new Error(`Unsupported opcode ${opcode}`);
                        const result = handler(ctx, intOp, stringOp);
                        if (result) {
                            if (result.jump !== undefined) pc += result.jump;
                            if (result.return) this.executionState = ExecutionState.FINISHED;
                            else if (result.state !== undefined) this.executionState = result.state;
                        }
                    }
                }
                if (this.intStackSize < 0 || this.stringStackSize < 0 || this.longStackSize < 0) {
                    throw new RangeError("CS2 stack underflow");
                }
            } catch (error) {
                if (error instanceof ScriptEndSignal) {
                    while (restoreCallerFrame()) {}
                    this.executionState = ExecutionState.FINISHED;
                    return;
                }
                if (error instanceof Cs2Error) throw error;
                throw this.createError(error.message, currentScript, pc, opcode, error);
            }
            if (this.executionState === ExecutionState.FINISHED && restoreCallerFrame()) {
                pc = current.pc;
                this.executionState = ExecutionState.RUNNING;
            }
            if (this.executionState !== ExecutionState.RUNNING) return;
        }
        throw this.createError(`exceeded ${this.currentMaxOpcount} instructions`, currentScript,
            this.currentPc, instructions[this.currentPc]);
    }

    setEventHandlerByUid(eventType) {
        this.setEventHandler(this.widgetManager.getWidgetByUid(this.popInt()), eventType);
    }

    setEventHandler(widget, eventType) {
        if (!widget) throw new Error(`Missing widget for ${eventType}`);
        let signature = this.popString();
        if (typeof signature !== "string") throw new Error("Invalid widget listener signature");
        let triggers;
        if (signature.endsWith("Y")) {
            const count = this.popInt();
            if (count < 0 || count > this.intStackSize) throw new RangeError("CS2 integer stack underflow");
            triggers = new Array(count);
            for (let i = count - 1; i >= 0; i--) triggers[i] = this.intStack[--this.intStackSize];
            signature = signature.slice(0, -1);
        }

        const args = new Array(signature.length + 1);
        for (let index = signature.length - 1; index >= 0; index--) {
            args[index + 1] = "sWX".includes(signature[index]) ? this.popString() : this.popInt();
        }
        const scriptId = args[0] = this.popInt();
        widget.hasListener = true;
        widget[eventType] = scriptId === -1 ? null : args;
        if (eventType === "onTimer") this.widgetManager.updateTimerWidget(widget);
        if (eventType === "onVarTransmit") widget.varTransmitTriggers = triggers?.length ? triggers : undefined;
        if (eventType === "onInvTransmit") widget.invTransmitTriggers = triggers?.length ? triggers : undefined;
        if (eventType === "onStatTransmit") widget.statTransmitTriggers = triggers?.length ? triggers : undefined;
        markWidgetInteractionDirty(widget);
    }
}
