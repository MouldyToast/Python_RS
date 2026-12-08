// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { Opcodes } from "../Opcodes.js";
const operandText = value => value === null ? "null" : value ?? "";


export function registerStringOps(handlers) {
    handlers.set(Opcodes.PARAHEIGHT, ctx => {
        const fontId = ctx.popInt(), width = ctx.popInt();
        const text = ctx.popString();
        ctx.pushInt(ctx.context.countTextLines?.(text, fontId, width) ?? 0);
    });
    handlers.set(Opcodes.PARAWIDTH, ctx => {
        const fontId = ctx.popInt(), width = ctx.popInt();
        const text = ctx.popString();
        ctx.pushInt(ctx.context.measureParagraphWidth?.(text, fontId, width) ?? 0);
    });
    handlers.set(Opcodes.JOIN_STRING, (ctx, intOp) => {
        const count = intOp;
        // PERF: Use array join pattern instead of O(n²) string concatenation
        if (count <= 0) {
            ctx.pushString("");
            return;
        }
        if (count === 1) {
            // Fast path for single string
            ctx.pushString(operandText(ctx.stringStack[--ctx.stringStackSize]));
            return;
        }
        // Collect strings into array (in correct order) then join
        const parts = new Array(count);
        for (let i = count - 1; i >= 0; i--) {
            parts[i] = operandText(ctx.stringStack[--ctx.stringStackSize]);
        }
        ctx.pushString(parts.join(""));
    });

    handlers.set(Opcodes.TOSTRING, (ctx) => {
        const val = ctx.intStack[--ctx.intStackSize];
        ctx.pushString(val !== undefined && val !== null ? val.toString() : "0");
    });

    handlers.set(Opcodes.STRING_LENGTH, (ctx) => {
        const str = ctx.stringStack[--ctx.stringStackSize] ?? "";
        ctx.pushInt(str.length);
    });
}
