// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { Opcodes } from "../Opcodes.js";
const isIntBit = bit => bit >= 0 && bit < 32;


export function registerMathOps(handlers) {
    handlers.set(Opcodes.GETBIT_RANGE, ctx => {
        const [value, low, high] = ctx.takeInts(3);
        const drop = 31 - high;
        ctx.pushInt(isIntBit(low) && isIntBit(high) ? (value << drop) >>> (low + drop) : value);
    });
    handlers.set(Opcodes.SETBIT_RANGE_VALUE, ctx => {
        const [value, bits, low, high] = ctx.takeInts(4);
        if (!isIntBit(low) || !isIntBit(high)) return ctx.pushInt(value);
        const count = high - low + 1;
        if (count < 0) throw new Error("RuntimeException");
        const mask = count === 32 ? -1 : ((1 << count) - 1) | 0;
        ctx.pushInt((value & ~(mask << low)) | (Math.min(bits, mask) << low));
    });
    handlers.set(Opcodes.INVPOW, ctx => {
        const [base, exponent] = ctx.takeInts(2);
        if (!base) return ctx.pushInt(0);
        if (!exponent) return ctx.pushInt(2147483647);
        if (exponent === 3) return ctx.pushInt(Math.cbrt(base));
        if (exponent === 4) return ctx.pushInt(Math.sqrt(Math.sqrt(base)));
        ctx.pushInt(Math.pow(base, 1 / exponent));
    });
    handlers.set(Opcodes.POW, ctx => {
        const [base, exponent] = ctx.takeInts(2);
        ctx.pushInt(base ? Math.max(-2147483648, Math.min(2147483647, Math.pow(base, exponent))) : 0);
    });
    handlers.set(Opcodes.ADD, (ctx) => {
        const b = ctx.intStack[--ctx.intStackSize];
        const a = ctx.intStack[--ctx.intStackSize];
        ctx.pushInt(a + b);
    });

    handlers.set(Opcodes.SUB, (ctx) => {
        const b = ctx.intStack[--ctx.intStackSize];
        const a = ctx.intStack[--ctx.intStackSize];
        ctx.pushInt(a - b);
    });

    handlers.set(Opcodes.MULTIPLY, (ctx) => {
        const b = ctx.intStack[--ctx.intStackSize];
        const a = ctx.intStack[--ctx.intStackSize];
        ctx.pushInt(Math.imul(a, b));
    });

    handlers.set(Opcodes.DIV, (ctx) => {
        const b = ctx.intStack[--ctx.intStackSize];
        const a = ctx.intStack[--ctx.intStackSize];
        if (b === 0) {
            throw new Error("RuntimeException");
        }
        ctx.pushInt((a / b) | 0);
    });

    handlers.set(Opcodes.INTERPOLATE, ctx => {
        const [a, b, c, d, e] = ctx.takeInts(5);
        const denominator = (d - c) | 0;
        if (denominator === 0) throw new Error("INTERPOLATE divide by zero");
        ctx.pushInt(a + (Math.imul(b - a, e - c) / denominator | 0));
    });

    handlers.set(Opcodes.MOD, (ctx) => {
        const b = ctx.intStack[--ctx.intStackSize];
        const a = ctx.intStack[--ctx.intStackSize];
        if (b === 0) {
            throw new Error("RuntimeException");
        }
        ctx.pushInt(a % b);
    });

    handlers.set(Opcodes.OR, ctx => { const [a, b] = ctx.takeInts(2); ctx.pushInt(a | b); });

    handlers.set(Opcodes.SETBIT, (ctx) => {
        const bit = ctx.intStack[--ctx.intStackSize];
        const value = ctx.intStack[--ctx.intStackSize];
        // A bit index outside 0-31 leaves the value as it is.
        ctx.pushInt(isIntBit(bit) ? value | (1 << bit) : value);
    });

    handlers.set(Opcodes.CLEARBIT, (ctx) => {
        const bit = ctx.intStack[--ctx.intStackSize];
        const value = ctx.intStack[--ctx.intStackSize];
        ctx.pushInt(isIntBit(bit) ? value & ~(1 << bit) : value);
    });

    handlers.set(Opcodes.TESTBIT, (ctx) => {
        const bit = ctx.intStack[--ctx.intStackSize];
        const value = ctx.intStack[--ctx.intStackSize];
        ctx.pushInt(isIntBit(bit) && (value & (1 << bit)) !== 0 ? 1 : 0);
    });

    handlers.set(Opcodes.MIN, (ctx) => {
        const b = ctx.intStack[--ctx.intStackSize];
        const a = ctx.intStack[--ctx.intStackSize];
        ctx.pushInt(Math.min(a, b));
    });

    handlers.set(Opcodes.MAX, (ctx) => {
        const b = ctx.intStack[--ctx.intStackSize];
        const a = ctx.intStack[--ctx.intStackSize];
        ctx.pushInt(Math.max(a, b));
    });

    handlers.set(Opcodes.SCALE, (ctx) => {
        // OSRS original: (c * a) / b using 64-bit arithmetic
        // Stack order: a (bottom), b, c (top)
        const c = ctx.intStack[--ctx.intStackSize];
        const b = ctx.intStack[--ctx.intStackSize];
        const a = ctx.intStack[--ctx.intStackSize];
        if (b === 0) {
            throw new Error("RuntimeException");
        }
        // Use BigInt for 64-bit precision like OSRS uses long
        const result = Number((BigInt(c) * BigInt(a)) / BigInt(b));
        ctx.pushInt(result | 0);
    });
}
