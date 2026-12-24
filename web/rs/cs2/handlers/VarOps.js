// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { Opcodes } from "../Opcodes.js";

function popArrayValue(ctx, type) {
    if (type === 2 || type === 115) return ctx.popString();
    if (type === 0 || type === 49 || type === 105) return ctx.popInt();
    if (type === -1) return null;
    throw new Error(`Unsupported CS2 array value type ${type}`);
}

function arrayCountedRange(array, start, count) {
    if (!Array.isArray(array)) throw new TypeError("Expected CS2 array");
    const from = Math.max(0, start);
    const end = (from + count) | 0;
    const to = count < 0 || end < 0 ? array.length : Math.min(array.length, end);
    if (from > to) throw new RangeError("Invalid CS2 array range");
    return [from, to];
}

export function registerVarOps(handlers) {
    handlers.set(Opcodes.ARRAY_NEW, ctx => {
        ctx.intStackSize -= 3;
        const type = ctx.intStack[ctx.intStackSize];
        const length = ctx.intStack[ctx.intStackSize + 1];
        const capacity = ctx.intStack[ctx.intStackSize + 2];
        if (length < 0 || Math.max(length, capacity) > 5000) throw new RangeError("Invalid CS2 array size");
        ctx.pushString(new Array(length).fill(type === 115 ? "" : type === 105 || type === 49 ? 0 : -1));
    });
    handlers.set(Opcodes.ARRAY_PUSH, ctx => {
        const value = popArrayValue(ctx, ctx.popInt());
        const array = ctx.popString();
        if (!Array.isArray(array) || array.length >= 5000) throw new RangeError("Invalid CS2 array push");
        array.push(value);
    });
    handlers.set(Opcodes.ARRAY_JOIN, ctx => {
        const separator = ctx.popString(), array = ctx.popString();
        if (!Array.isArray(array) || typeof separator !== "string") throw new TypeError("Invalid CS2 array join");
        ctx.pushString(array.join(separator));
    });
    handlers.set(Opcodes.ARRAY_LENGTH, ctx => ctx.pushInt(ctx.popString()?.length ?? 0));
    handlers.set(Opcodes.ENUM_GETINPUTS, ctx => {
        ctx.intStackSize -= 2;
        const enumId = ctx.intStack[ctx.intStackSize + 1];
        ctx.pushString(Array.from(ctx.loadEnum(enumId)?.keys ?? []));
    });
    handlers.set(Opcodes.ARRAY_SORT, ctx => {
        const secondary = ctx.popString();
        const primary = ctx.popString();
        if (!Array.isArray(primary) || (secondary != null && !Array.isArray(secondary))) {
            throw new TypeError("Expected CS2 arrays");
        }
        const compare = (a, b) => typeof a === "number" && typeof b === "number" ? a - b : (a > b) - (a < b);
        const order = Array.from(primary.keys()).sort((a, b) => compare(primary[a], primary[b]));
        const sorted = order.map(index => primary[index]);
        if (secondary && secondary !== primary) {
            const paired = order.map(index => secondary[index]);
            for (let index = 0; index < paired.length; index++) secondary[index] = paired[index];
        }
        for (let index = 0; index < sorted.length; index++) primary[index] = sorted[index];
    });
    handlers.set(Opcodes.ARRAY_COUNT_MATCHES, ctx => {
        ctx.intStackSize -= 3;
        const start = ctx.intStack[ctx.intStackSize];
        const end = ctx.intStack[ctx.intStackSize + 1];
        const type = ctx.intStack[ctx.intStackSize + 2];
        const value = popArrayValue(ctx, type);
        const array = ctx.popString();
        let count = 0;
        const length = array?.length ?? 0;
        const limit = end < 0 ? length : Math.min(end, length);
        for (let index = Math.max(0, start); index < limit; index++) {
            if (array[index] === value) count++;
        }
        ctx.pushInt(count);
    });
    handlers.set(Opcodes.ARRAY_FILL, ctx => {
        ctx.intStackSize -= 3;
        const start = ctx.intStack[ctx.intStackSize];
        const count = ctx.intStack[ctx.intStackSize + 1];
        const type = ctx.intStack[ctx.intStackSize + 2];
        const value = popArrayValue(ctx, type);
        const array = ctx.popString();
        const [from, to] = arrayCountedRange(array, start, count);
        array.fill(value, from, to);
    });
    handlers.set(Opcodes.ARRAY_FILL_SEQUENCE, ctx => {
        ctx.intStackSize -= 3;
        const first = ctx.intStack[ctx.intStackSize];
        const start = ctx.intStack[ctx.intStackSize + 1];
        const count = ctx.intStack[ctx.intStackSize + 2];
        const array = ctx.popString();
        const [from, to] = arrayCountedRange(array, start, count);
        for (let i = from; i < to; i++) array[i] = (first + i - from) | 0;
    });
    handlers.set(Opcodes.ARRAY_MAX_VALUE, ctx => {
        const array = ctx.popString();
        if (!Array.isArray(array)) throw new TypeError("Expected CS2 array");
        const max = array.reduce((highest, value) => highest == null || value > highest ? value : highest, null);
        if (max == null || typeof max === "number") ctx.pushInt(max ?? -1);
        else ctx.pushString(String(max));
    });
    handlers.set(Opcodes.GET_VARP, (ctx, intOp) => {
        ctx.pushInt(ctx.varManager.getVarp(intOp));
    });

    handlers.set(Opcodes.SET_VARP, (ctx, intOp) => {
        const val = ctx.intStack[--ctx.intStackSize];
        ctx.varManager.setVarp(intOp, val);
    });

    handlers.set(Opcodes.GET_VARBIT, (ctx, intOp) => {
        ctx.pushInt(ctx.varManager.getVarbit(intOp));
    });

    handlers.set(Opcodes.SET_VARBIT, (ctx, intOp) => {
        const val = ctx.intStack[--ctx.intStackSize];
        ctx.varManager.setVarbit(intOp, val);
    });

    handlers.set(Opcodes.GET_VARC_INT, (ctx, intOp) => {
        ctx.pushInt(ctx.varManager.getVarcInt(intOp));
    });

    handlers.set(Opcodes.SET_VARC_INT, (ctx, intOp) => {
        const val = ctx.intStack[--ctx.intStackSize];
        ctx.varManager.setVarcInt(intOp, val);
    });

    handlers.set(Opcodes.GET_VARC_STRING, (ctx, intOp) => {
        ctx.pushString(ctx.varManager.getVarcString(intOp));
    });

    handlers.set(Opcodes.SET_VARC_STRING, (ctx, intOp) => {
        const val = ctx.stringStack[--ctx.stringStackSize];
        ctx.varManager.setVarcString(intOp, val);
    });
}
