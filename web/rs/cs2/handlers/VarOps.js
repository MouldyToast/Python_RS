// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { Opcodes } from "../Opcodes.js";

export function registerVarOps(handlers) {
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
