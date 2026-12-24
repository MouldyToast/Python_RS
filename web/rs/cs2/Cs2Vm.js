// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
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
const handlers = createOpcodeHandlers();

function frame(script, intArgs, objectArgs, longArgs) {
    const localInts = new Int32Array(script.localIntCount);
    const localObjects = new Array(script.localObjCount).fill(null);
    const localLongs = new BigInt64Array(script.localLongCount);
    localInts.set(intArgs);
    localLongs.set(longArgs);
    if (objectArgs.length > localObjects.length) throw new RangeError("Too many CS2 object arguments");
    for (let index = 0; index < objectArgs.length; index++) localObjects[index] = objectArgs[index];
    return {script, pc: 0, localInts, localObjects, localLongs};
}

export class Cs2Vm {
    static MAX_OPCOUNT = 500000;
    static MAX_CALL_DEPTH = 50;

    constructor(context) {
        this.context = context;
    }

    get widgetManager() { return this.context.widgetManager; }
    get varManager() { return this.context.varManager; }
    get paramTypeLoader() { return this.context.paramTypeLoader; }
    get structTypeLoader() { return this.context.structTypeLoader; }
    loadEnum(enumId) {
        return this.context.getEnumOverride?.(enumId) ?? this.context.enumTypeLoader?.load(enumId);
    }
    runningScriptIds() {
        return this.currentFrame ? [...this.callStack.map(frame => frame.script.id), this.currentFrame.script.id] : [];
    }

    get canvasWidth() { return this.widgetManager.canvasWidth; }
    get canvasHeight() { return this.widgetManager.canvasHeight; }
    getClientClock() { return this.context.getClientClock?.() ?? 0; }
    playSoundEffect(id, delay, repeats) { this.context.playSoundEffect?.(id, delay, repeats); }

    pushInt(value) { this.intStack[this.intStackSize++] = value | 0; }
    pushString(value) { this.stringStack[this.stringStackSize++] = value; }
    popInt() { return this.takeInts(1)[0]; }

    takeInts(count) {
        if (count < 0 || count > this.intStackSize) throw new RangeError("CS2 integer stack underflow");
        const end = this.intStackSize;
        this.intStackSize -= count;
        return this.intStack.slice(this.intStackSize, end);
    }

    pushLong(value) {
        this.longStack[this.longStackSize++] = BigInt.asIntN(64, value);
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
        this.intStack = [];
        this.stringStack = [];
        this.longStack = [];
        this.intStackSize = this.stringStackSize = this.longStackSize = 0;
        this.widgetManager.beginBatch();
        try {
            this.executeInternal(script, intArgs, objectArgs, longArgs, maxOpcount, loadScript);
        } finally {
            this.currentFrame = this.callStack = undefined;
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
        const [crc, uid, slot] = this.takeInts(3);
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
        const callStack = this.callStack = [];
        let current = this.currentFrame = frame(script, intArgs, objectArgs, longArgs);
        for (let count = 0; count < maxOpcount; count++) {
            const {script: running, localInts, localObjects, localLongs} = current;
            const pc = current.pc++;
            if (pc >= running.instructions.length || pc < 0) throw new Error(`CS2 script ${running.id} left its instruction range at ${pc}`);
            const opcode = running.instructions[pc];
            const operand = running.intOperands[pc];
            try {
                switch (opcode) {
                    case Opcodes.ILOAD: this.pushInt(localInts[operand]); break;
                    case Opcodes.ISTORE: localInts[operand] = this.popInt(); break;
                    case Opcodes.OLOAD: this.pushString(localObjects[operand]); break;
                    case Opcodes.OSTORE: localObjects[operand] = this.popString(); break;
                    case Opcodes.DEFINE_ARRAY: {
                        const length = this.popInt();
                        const type = operand & 65535;
                        if (length < 0 || length > 100000) throw new RangeError("Invalid CS2 array length");
                        localObjects[operand >>> 16] = new Array(length).fill(type === 115 ? "" :
                            type === 105 || type === 49 ? 0 : -1);
                        break;
                    }
                    case Opcodes.GET_ARRAY_INT: {
                        const index = this.popInt(), array = localObjects[operand];
                        if (!Array.isArray(array) || index < 0 || index >= array.length) throw new RangeError("Invalid CS2 array index");
                        if (typeof array[index] === "number") this.pushInt(array[index]);
                        else this.pushString(array[index]);
                        break;
                    }
                    case Opcodes.SET_ARRAY_INT: {
                        const array = localObjects[operand];
                        if (!Array.isArray(array)) throw new TypeError("Missing CS2 array");
                        const value = typeof array[0] === "number" ? this.popInt() : this.popString();
                        const index = this.popInt();
                        if (index < 0 || index >= array.length) throw new RangeError("Invalid CS2 array index");
                        array[index] = value;
                        break;
                    }
                    case Opcodes.LCONST: this.pushLong(running.longOperands[pc]); break;
                    case Opcodes.POP_LONG: this.popLong(); break;
                    case Opcodes.LLOAD: this.pushLong(localLongs[operand]); break;
                    case Opcodes.LSTORE: localLongs[operand] = this.popLong(); break;
                    case Opcodes.IF_LCMPNE: {
                        const right = this.popLong();
                        if (this.popLong() !== right) current.pc += operand;
                        break;
                    }
                    case Opcodes.IF_LCMPEQ: {
                        const right = this.popLong();
                        if (this.popLong() === right) current.pc += operand;
                        break;
                    }
                    case Opcodes.IF_LCMPLT: {
                        const right = this.popLong();
                        if (this.popLong() < right) current.pc += operand;
                        break;
                    }
                    case Opcodes.IF_LCMPGT: {
                        const right = this.popLong();
                        if (this.popLong() > right) current.pc += operand;
                        break;
                    }
                    case Opcodes.IF_LCMPLE: {
                        const right = this.popLong();
                        if (this.popLong() <= right) current.pc += operand;
                        break;
                    }
                    case Opcodes.IF_LCMPGE: {
                        const right = this.popLong();
                        if (this.popLong() >= right) current.pc += operand;
                        break;
                    }
                    case Opcodes.SWITCH: {
                        const key = this.popInt();
                        current.pc += running.switches?.[operand]?.get(key) ?? 0;
                        break;
                    }
                    case Opcodes.INVOKE: {
                        const callee = loadScript(operand);
                        if (!callee) throw new Error(`Missing callee ${operand}`);
                        if (callStack.length >= Cs2Vm.MAX_CALL_DEPTH) throw new Error("CS2 call stack overflow");
                        const ints = this.takeInts(callee.intArgCount);
                        const objectEnd = this.stringStackSize;
                        const longEnd = this.longStackSize;
                        this.stringStackSize -= callee.objArgCount;
                        this.longStackSize -= callee.longArgCount;
                        callStack.push(current);
                        current = this.currentFrame = frame(callee, ints, this.stringStack.slice(this.stringStackSize, objectEnd),
                            this.longStack.slice(this.longStackSize, longEnd));
                        break;
                    }
                    default: {
                        const handler = handlers.get(opcode);
                        if (!handler) throw new Error(`Unsupported opcode ${opcode}`);
                        const result = handler(this, operand, running.stringOperands[pc]);
                        if (result?.stop) return;
                        if (result?.return) {
                            if (!callStack.length) return;
                            current = this.currentFrame = callStack.pop();
                        } else {
                            current.pc += result?.jump ?? 0;
                        }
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
            triggers = this.takeInts(this.popInt());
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
        this.widgetManager.invalidateWidgetRender(widget);
    }
}
