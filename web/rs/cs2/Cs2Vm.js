// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { markWidgetInteractionDirty } from "../../widgets/WidgetInteraction.js";
import { Opcodes } from "./Opcodes.js";
import { createOpcodeHandlers } from "./handlers/index.js";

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
const componentId = widget => widget?.id ?? widget?.uid ?? -1;
const EMPTY_LONGS = new BigInt64Array(0);

export class Cs2Vm {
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
        this.handlers = createOpcodeHandlers();
        this.handlerArray = Array.from({length: Cs2Vm.HANDLER_ARRAY_SIZE}, (_, i) => this.handlers.get(i));
        this.callStack = [];
        this.callStackDepth = 0;
        this.localIntPool = [];
        this.localStringPool = [];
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
    get paramTypeLoader() { return this.context.paramTypeLoader; }
    get structTypeLoader() { return this.context.structTypeLoader; }
    loadEnum(enumId) {
        return this.context.getEnumOverride?.(enumId) ?? this.context.enumTypeLoader?.load(enumId);
    }
    runningScriptIds() {
        if (!this.currentFrame) return [];
        const ids = this.callStack.slice(0, this.callStackDepth).map(frame => frame.script.id);
        ids.push(this.currentFrame.script.id);
        return ids;
    }

    get canvasWidth() { return this.widgetManager.canvasWidth; }
    get canvasHeight() { return this.widgetManager.canvasHeight; }
    getClientClock() { return this.context.getClientClock?.() ?? 0; }
    playSoundEffect(id, delay, repeats) { this.context.playSoundEffect?.(id, delay, repeats); }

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

    runScriptEvent(event, loadScript = this.context.loadScript) {
        const [scriptId, ...args] = event.args ?? [];
        if (!Number.isInteger(scriptId) || scriptId <= 0) return false;
        const script = loadScript(scriptId);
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

        const {activeWidget, dotWidget, eventDepth} = this;
        this.activeWidget = this.dotWidget = event.widget;
        this.eventDepth = event.depth ?? 0;
        try {
            this.run(script, intArgs, objectArgs, Cs2Vm.MAX_OPCOUNT, [], loadScript);
            return true;
        } finally {
            this.activeWidget = activeWidget;
            this.dotWidget = dotWidget;
            this.eventDepth = eventDepth;
        }
    }

    run(script, intArgs = [], objectArgs = [], maxOpcount = Cs2Vm.MAX_OPCOUNT, longArgs = [],
        loadScript = this.context.loadScript) {
        this.pendingTriggerOps = [];
        this.pendingResizeQueue = [];
        this.intStackSize = this.stringStackSize = this.longStackSize = 0;
        this.widgetManager.beginBatch();
        try {
            this.executeInternal(script, intArgs, objectArgs, longArgs, maxOpcount, loadScript);
        } finally {
            if (this.currentFrame) this.returnLocalArraysToPool(this.currentFrame);
            while (this.callStackDepth) this.returnLocalArraysToPool(this.callStack[--this.callStackDepth]);
            this.currentFrame = undefined;
            this.widgetManager.endBatch();
        }
        for (const {widget, depth} of this.pendingResizeQueue) this.context.triggerWidgetResize?.(widget, depth);
        // Script-triggered operations must run after the current listener.
        for (const {widget, op} of this.pendingTriggerOps) this.context.triggerWidgetOp?.(widget, op);
    }

    forwardIfTriggerOpLocal() {
        const signature = this.popString();
        const args = new Array(signature.length);
        for (let i = signature.length - 1; i >= 0; i--) {
            args[i] = signature[i] === "i" ? this.popInt() : this.popString();
        }
        this.intStackSize -= 3;
        const crc = this.intStack[this.intStackSize];
        const uid = this.intStack[this.intStackSize + 1];
        const slot = this.intStack[this.intStackSize + 2];
        const parent = this.widgetManager.getWidgetByUid(uid);
        const widget = slot === -1 ? parent : parent?.children?.[slot];
        if (!widget || !(this.widgetManager.getWidgetFlags(widget) & (1 << 23))) return;
        this.context.onIfTriggerOpLocal?.(uid, slot, widget.itemId ?? -1, crc, args);
    }

    queueTriggerOp(widget, op) {
        if (!widget || op < 1 || op > 10) throw new Error("Invalid widget operation");
        this.pendingTriggerOps.push({widget, op});
    }

    queueResize(widget) {
        if (!widget) throw new Error("Invalid resize component");
        if (!widget.onResize?.length) return {stop: true};
        const depth = this.eventDepth ?? 0;
        if (depth >= 10) throw new Error("CS2 widget resize depth exceeded");
        this.pendingResizeQueue.push({widget, depth: depth + 1});
    }

    executeInternal(script, intArgs, objectArgs, longArgs, maxOpcount, loadScript) {
        if (intArgs.length > script.localIntCount || objectArgs.length > script.localObjCount ||
            longArgs.length > (script.localLongCount ?? 0)) throw new RangeError("Too many CS2 arguments");
        let current = this.currentFrame = this.allocateFrameLocals(script);
        current.localInts.set(intArgs);
        current.localLongs.set(longArgs);
        for (let i = 0; i < objectArgs.length; i++) current.localStrings[i] = objectArgs[i];
        let {script: running, localInts, localStrings, localLongs} = current;
        let {instructions, intOperands, stringOperands, longOperands, switches} = running;
        for (let count = 0, pc = 0; count < maxOpcount; count++, pc++) {
            if (pc >= instructions.length || pc < 0) throw new Error(`CS2 script ${running.id} left its instruction range at ${pc}`);
            const opcode = instructions[pc];
            const operand = intOperands[pc];
            try {
                switch (opcode) {
                    case Opcodes.ILOAD: this.pushInt(localInts[operand]); break;
                    case Opcodes.ISTORE: localInts[operand] = this.popInt(); break;
                    case Opcodes.OLOAD: this.pushString(localStrings[operand]); break;
                    case Opcodes.OSTORE: localStrings[operand] = this.popString(); break;
                    case Opcodes.DEFINE_ARRAY: {
                        const length = this.popInt();
                        const type = operand & 65535;
                        if (length < 0 || length > 100000) throw new RangeError("Invalid CS2 array length");
                        localStrings[operand >>> 16] = new Array(length).fill(type === 115 ? "" :
                            type === 105 || type === 49 ? 0 : -1);
                        break;
                    }
                    case Opcodes.GET_ARRAY_INT: {
                        const index = this.popInt(), array = localStrings[operand];
                        if (!Array.isArray(array) || index < 0 || index >= array.length) throw new RangeError("Invalid CS2 array index");
                        if (typeof array[index] === "number") this.pushInt(array[index]);
                        else this.pushString(array[index]);
                        break;
                    }
                    case Opcodes.SET_ARRAY_INT: {
                        const array = localStrings[operand];
                        if (!Array.isArray(array)) throw new TypeError("Missing CS2 array");
                        const value = typeof array[0] === "number" ? this.popInt() : this.popString();
                        const index = this.popInt();
                        if (index < 0 || index >= array.length) throw new RangeError("Invalid CS2 array index");
                        array[index] = value;
                        break;
                    }
                    case Opcodes.LCONST: this.pushLong(longOperands[pc]); break;
                    case Opcodes.POP_LONG: this.popLong(); break;
                    case Opcodes.LLOAD: this.pushLong(localLongs[operand]); break;
                    case Opcodes.LSTORE: localLongs[operand] = this.popLong(); break;
                    case Opcodes.IF_LCMPNE: {
                        const right = this.popLong();
                        if (this.popLong() !== right) pc += operand;
                        break;
                    }
                    case Opcodes.IF_LCMPEQ: {
                        const right = this.popLong();
                        if (this.popLong() === right) pc += operand;
                        break;
                    }
                    case Opcodes.IF_LCMPLT: {
                        const right = this.popLong();
                        if (this.popLong() < right) pc += operand;
                        break;
                    }
                    case Opcodes.IF_LCMPGT: {
                        const right = this.popLong();
                        if (this.popLong() > right) pc += operand;
                        break;
                    }
                    case Opcodes.IF_LCMPLE: {
                        const right = this.popLong();
                        if (this.popLong() <= right) pc += operand;
                        break;
                    }
                    case Opcodes.IF_LCMPGE: {
                        const right = this.popLong();
                        if (this.popLong() >= right) pc += operand;
                        break;
                    }
                    case Opcodes.SWITCH: {
                        const key = this.popInt();
                        pc += switches?.[operand]?.get(key) ?? 0;
                        break;
                    }
                    case Opcodes.RETURN:
                        if (!this.callStackDepth) return;
                        this.returnLocalArraysToPool(current);
                        current = this.currentFrame = this.callStack[--this.callStackDepth];
                        ({script: running, localInts, localStrings, localLongs} = current);
                        ({instructions, intOperands, stringOperands, longOperands, switches} = running);
                        pc = current.pc;
                        break;
                    case Opcodes.INVOKE: {
                        const callee = loadScript(operand);
                        if (!callee) throw new Error(`Missing callee ${operand}`);
                        if (this.callStackDepth >= Cs2Vm.MAX_CALL_DEPTH) throw new Error("CS2 call stack overflow");
                        if (callee.intArgCount > this.intStackSize || callee.objArgCount > this.stringStackSize ||
                            callee.longArgCount > this.longStackSize) throw new RangeError("CS2 stack underflow");
                        if (callee.intArgCount > callee.localIntCount || callee.objArgCount > callee.localObjCount ||
                            callee.longArgCount > callee.localLongCount) throw new RangeError("Too many CS2 arguments");
                        const next = this.allocateFrameLocals(callee);
                        for (let i = callee.intArgCount - 1; i >= 0; i--) next.localInts[i] = this.intStack[--this.intStackSize];
                        for (let i = callee.objArgCount - 1; i >= 0; i--) next.localStrings[i] = this.stringStack[--this.stringStackSize];
                        for (let i = callee.longArgCount - 1; i >= 0; i--) next.localLongs[i] = this.longStack[--this.longStackSize];
                        current.pc = pc;
                        this.callStack[this.callStackDepth++] = current;
                        current = this.currentFrame = next;
                        ({script: running, localInts, localStrings, localLongs} = current);
                        ({instructions, intOperands, stringOperands, longOperands, switches} = running);
                        pc = -1;
                        break;
                    }
                    default: {
                        const handler = opcode < Cs2Vm.HANDLER_ARRAY_SIZE ? this.handlerArray[opcode] : this.handlers.get(opcode);
                        if (!handler) throw new Error(`Unsupported opcode ${opcode}`);
                        const result = handler(this, operand, stringOperands[pc]);
                        if (result?.stop) return;
                        if (result?.jump) pc += result.jump;
                    }
                }
                if (this.intStackSize < 0 || this.stringStackSize < 0 || this.longStackSize < 0) {
                    throw new RangeError("CS2 stack underflow");
                }
            } catch (error) {
                throw new Error(`CS2 script ${running.id} at instruction ${pc} (opcode ${opcode}): ${error.message}`, {cause: error});
            }
        }
        throw new Error(`CS2 script ${script.id} exceeded ${maxOpcount} instructions`);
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
        if (eventType === "onVarTransmit") widget.varTransmitTriggers = triggers?.length ? triggers : undefined;
        if (eventType === "onInvTransmit") widget.invTransmitTriggers = triggers?.length ? triggers : undefined;
        if (eventType === "onStatTransmit") widget.statTransmitTriggers = triggers?.length ? triggers : undefined;
        markWidgetInteractionDirty(widget);
    }
}
