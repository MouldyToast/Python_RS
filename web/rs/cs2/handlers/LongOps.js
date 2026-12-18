// Adapted from TSPS cbf76998e. See web/LICENSE-cache-model-reader.
import { Opcodes } from "../Opcodes.js";

export function registerLongOps(handlers) {
    handlers.set(Opcodes.INT_TO_LONG, ctx => ctx.pushLong(BigInt(ctx.popInt())));
    handlers.set(Opcodes.LONG_ADD, ctx => {
        const sum = ctx.popLong() + ctx.popLong();
        if (BigInt.asIntN(64, sum) !== sum) throw new Error("RuntimeException");
        ctx.pushLong(sum);
    });
    handlers.set(Opcodes.TOSTRING_LONG, ctx => ctx.pushString(ctx.popLong().toString()));
}
