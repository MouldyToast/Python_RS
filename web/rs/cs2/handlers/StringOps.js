// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { compareStringsOsrs } from "../StringCollation.js";
import { Opcodes } from "../Opcodes.js";
const operandText = value => value === null ? "null" : value ?? "";


export function registerStringOps(handlers) {
    handlers.set(Opcodes.SUBSTRING, ctx => {
        ctx.intStackSize -= 2;
        const start = ctx.intStack[ctx.intStackSize];
        const end = ctx.intStack[ctx.intStackSize + 1];
        const text = ctx.popString();
        if (typeof text !== "string" || start < 0 || end > text.length || start > end) throw new Error("Invalid substring bounds");
        ctx.pushString(text.substring(start, end));
    });
    handlers.set(Opcodes.APPEND_CHAR, ctx => ctx.pushString(operandText(ctx.popString()) + String.fromCharCode(ctx.popInt())));
    handlers.set(Opcodes.TEXT_SWITCH, ctx => {
        const second = ctx.popString(), first = ctx.popString();
        ctx.pushString(ctx.popInt() === 1 ? first : second);
    });
    handlers.set(Opcodes.COMPARE, ctx => {
        const right = ctx.popString() ?? "";
        ctx.pushInt(Math.sign(compareStringsOsrs(ctx.popString() ?? "", right)));
    });
    handlers.set(Opcodes.APPEND, ctx => {
        const right = operandText(ctx.popString());
        ctx.pushString(operandText(ctx.popString()) + right);
    });
    handlers.set(Opcodes.LOWERCASE, ctx => ctx.pushString((ctx.popString() ?? "").toLowerCase()));
    handlers.set(Opcodes.REMOVETAGS, ctx => ctx.pushString((ctx.popString() ?? "").replace(/<[^>]*>/g, "")));
    handlers.set(Opcodes.ESCAPE, ctx => ctx.pushString((ctx.popString() ?? "").replace(/[<>@]/g,
        ch => ({"<": "<lt>", ">": "<gt>", "@": "<at>"})[ch])));
    handlers.set(Opcodes.CHAR_ISPRINTABLE, ctx => {
        const ch = ctx.popInt();
        ctx.pushInt(Number((ch >= 32 && ch <= 126) || (ch >= 160 && ch <= 255) ||
            [0x20ac, 0x152, 0x2014, 0x153, 0x178].includes(ch)));
    });
    handlers.set(Opcodes.CHAR_ISALPHANUMERIC, ctx => ctx.pushInt(Number(/^[a-zA-Z0-9]$/.test(String.fromCharCode(ctx.popInt())))));
    handlers.set(Opcodes.CHAR_ISNUMERIC, ctx => ctx.pushInt(Number(/^[0-9]$/.test(String.fromCharCode(ctx.popInt())))));
    handlers.set(Opcodes.STRING_INDEXOF_CHAR, ctx => {
        const ch = ctx.popInt();
        ctx.pushInt((ctx.popString() ?? "").indexOf(String.fromCharCode(ch)));
    });
    handlers.set(Opcodes.STRING_INDEXOF_STRING, ctx => {
        const needle = ctx.popString() ?? "";
        ctx.pushInt((ctx.popString() ?? "").indexOf(needle, ctx.popInt()));
    });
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
