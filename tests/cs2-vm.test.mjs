import assert from "node:assert/strict";
import test from "node:test";
import { Cs2Vm } from "../web/rs/cs2/Cs2Vm.js";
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
    const widget = {uid: 10, onResize: [3]};
    const child = script(2, [CC_CALLONRESIZE, CC_CALLONRESIZE, -1], [0, 1, 0]);
    const caller = script(1, [ICONST, CC_TRIGGEROP, INVOKE, -1], [2, 0, 2, 0]);
    const vm = fixture({
        loadScript: () => child,
        triggerWidgetResize: (w, depth) => actions.push(["resize", w.uid, depth]),
        triggerWidgetOp: (w, op) => actions.push(["op", w.uid, op]),
    });
    vm.activeWidget = widget;
    vm.dotWidget = {uid: 11};
    vm.run(caller);
    assert.deepEqual(actions, [["resize", 10, 1], ["op", 10, 2]]);
    assert.deepEqual(vm.runningScriptIds(), []);
    vm.run(script(3, [RETURN], [0]));
    assert.equal(actions.length, 2);
});
