// Adapted from TSPS cbf76998e. See web/LICENSE-cache-model-reader.
import { Opcodes } from "../Opcodes.js";

export function registerLongOps(handlers) {
    handlers.set(Opcodes.PUSH_VAR_LONG, (ctx, id) => ctx.pushLong(ctx.varManager.varpLongs.get(id) ?? 0n));
    handlers.set(Opcodes.POP_VAR_LONG, (ctx, id) => ctx.varManager.varpLongs.set(id, ctx.popLong()));
    handlers.set(Opcodes.INT_TO_LONG, ctx => ctx.pushLong(BigInt(ctx.popInt())));
    const binary = operation => ctx => {
        const b = ctx.popLong(), a = ctx.popLong();
        const result = operation(a, b);
        if (BigInt.asIntN(64, result) !== result) throw new Error("RuntimeException");
        ctx.pushLong(result);
    };
    handlers.set(Opcodes.LONG_ADD, binary((a, b) => a + b));
    handlers.set(Opcodes.LONG_SUB, binary((a, b) => a - b));
    handlers.set(Opcodes.LONG_MULTIPLY, binary((a, b) => a === -(1n << 63n) && b === -1n ? a : a * b));
    handlers.set(Opcodes.LONG_DIVIDE, ctx => {
        const b = ctx.popLong(), a = ctx.popLong();
        if (!b) throw new Error("RuntimeException");
        ctx.pushLong(a / b);
    });
    handlers.set(Opcodes.TOSTRING_LONG, ctx => ctx.pushString(ctx.popLong().toString()));
}
