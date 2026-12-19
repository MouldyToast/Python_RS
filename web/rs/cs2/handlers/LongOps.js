// Adapted from TSPS cbf76998e. See web/LICENSE-cache-model-reader.
import { Opcodes } from "../Opcodes.js";

export function registerLongOps(handlers) {
    handlers.set(Opcodes.PUSH_VAR_LONG, (ctx, id) => ctx.pushLong(ctx.varManager.varpLongs.get(id) ?? 0n));
    handlers.set(Opcodes.POP_VAR_LONG, (ctx, id) => ctx.varManager.varpLongs.set(id, ctx.popLong()));
    handlers.set(Opcodes.INT_TO_LONG, ctx => ctx.pushLong(BigInt(ctx.popInt())));
    handlers.set(Opcodes.LONG_ADD, ctx => {
        const sum = ctx.popLong() + ctx.popLong();
        if (BigInt.asIntN(64, sum) !== sum) throw new Error("RuntimeException");
        ctx.pushLong(sum);
    });
    handlers.set(Opcodes.TOSTRING_LONG, ctx => ctx.pushString(ctx.popLong().toString()));
}
