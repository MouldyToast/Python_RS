// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { Opcodes } from "../Opcodes.js";

export function registerCoreOps(handlers) {
    handlers.set(Opcodes.ICONST, (ctx, intOp) => {
        ctx.pushInt(intOp);
    });

    handlers.set(Opcodes.SCONST, (ctx, _intOp, stringOp) => {
        ctx.pushString(stringOp || "");
    });

    handlers.set(Opcodes.PUSH_NULL, (ctx) => {
        ctx.pushString(null);
    });

    handlers.set(Opcodes.POP_INT, (ctx) => {
        ctx.intStackSize--;
    });

    handlers.set(Opcodes.POP_OBJECT, (ctx) => {
        ctx.stringStackSize--;
    });

    handlers.set(Opcodes.JUMP, (ctx, intOp) => {
        return { jump: intOp };
    });

    handlers.set(Opcodes.IF_ICMPEQ, (ctx, intOp) => {
        const b = ctx.intStack[--ctx.intStackSize];
        const a = ctx.intStack[--ctx.intStackSize];
        if (a === b) return { jump: intOp };
    });

    handlers.set(Opcodes.IF_ICMPNE, (ctx, intOp) => {
        const b = ctx.intStack[--ctx.intStackSize];
        const a = ctx.intStack[--ctx.intStackSize];
        if (a !== b) return { jump: intOp };
    });

    handlers.set(Opcodes.IF_ICMPLT, (ctx, intOp) => {
        const b = ctx.intStack[--ctx.intStackSize];
        const a = ctx.intStack[--ctx.intStackSize];
        if (a < b) return { jump: intOp };
    });

    handlers.set(Opcodes.IF_ICMPGT, (ctx, intOp) => {
        const b = ctx.intStack[--ctx.intStackSize];
        const a = ctx.intStack[--ctx.intStackSize];
        if (a > b) return { jump: intOp };
    });

    handlers.set(Opcodes.IF_ICMPLE, (ctx, intOp) => {
        const b = ctx.intStack[--ctx.intStackSize];
        const a = ctx.intStack[--ctx.intStackSize];
        if (a <= b) return { jump: intOp };
    });

    handlers.set(Opcodes.IF_ICMPGE, (ctx, intOp) => {
        const b = ctx.intStack[--ctx.intStackSize];
        const a = ctx.intStack[--ctx.intStackSize];
        if (a >= b) return { jump: intOp };
    });

    handlers.set(Opcodes.RETURN, () => {
        return { return: true };
    });
}
