// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { Opcodes } from "../Opcodes.js";

export function registerVarOps(handlers) {
    handlers.set(Opcodes.ARRAY_LENGTH, ctx => ctx.pushInt(ctx.popString()?.length ?? 0));
    handlers.set(Opcodes.ENUM_GETINPUTS, ctx => {
        const [, enumId] = ctx.takeInts(2);
        ctx.pushString(Array.from(ctx.enumTypeLoader?.load(enumId)?.keys ?? []));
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
        const [start, end, type] = ctx.takeInts(3);
        let value;
        if (type === 2 || type === 115) value = ctx.popString();
        else if (type === 0 || type === 49 || type === 105) value = ctx.popInt();
        else if (type === -1) value = null;
        else throw new Error(`Unsupported CS2 array value type ${type}`);
        const array = ctx.popString();
        let count = 0;
        const length = array?.length ?? 0;
        const limit = end < 0 ? length : Math.min(end, length);
        for (let index = Math.max(0, start); index < limit; index++) {
            if (array[index] === value) count++;
        }
        ctx.pushInt(count);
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
