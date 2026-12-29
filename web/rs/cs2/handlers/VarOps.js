// Adapted from TSPS 0f1cc4d6f. See web/LICENSE-cache-model-reader.
import { createTypedArrayFromCode, popTypedValue, requireCs2ArrayObject } from "../Cs2ArrayObject.js";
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

    handlers.set(Opcodes.DEFINE_ARRAY, (ctx, intOp) => {
        const length = ctx.popInt();
        ctx.setLocalString(intOp >> 16, createTypedArrayFromCode(intOp & 0xffff, length));
    });
    handlers.set(Opcodes.GET_ARRAY_INT, (ctx, intOp) => {
        const index = ctx.popInt();
        const array = requireCs2ArrayObject(ctx.getLocalString(intOp));
        if (array.valueType === "int") ctx.pushInt(array.getInt(index));
        else ctx.pushString(array.getObject(index));
    });
    handlers.set(Opcodes.SET_ARRAY_INT, (ctx, intOp) => {
        const array = requireCs2ArrayObject(ctx.getLocalString(intOp));
        if (array.valueType === "int") {
            const value = ctx.popInt();
            array.setAt(ctx.popInt(), value);
        } else {
            array.setAt(ctx.popInt(), ctx.popString());
        }
    });

    const popArray = ctx => requireCs2ArrayObject(ctx.popString());
    const popValue = (ctx, type) => popTypedValue(type, () => ctx.popInt(), () => ctx.popString());

    handlers.set(Opcodes.ARRAY_SORT, ctx => {
        const secondary = ctx.popString();
        popArray(ctx).sortAllWith(secondary == null ? null : requireCs2ArrayObject(secondary));
    });
    handlers.set(Opcodes.ARRAY_LENGTH, ctx => {
        const value = ctx.popString();
        ctx.pushInt(value == null ? 0 : requireCs2ArrayObject(value).length);
    });
    handlers.set(Opcodes.ARRAY_COUNT_MATCHES, ctx => {
        const type = ctx.popInt(), end = ctx.popInt(), start = ctx.popInt();
        const value = popValue(ctx, type);
        const array = ctx.popString();
        ctx.pushInt(array == null ? 0 : requireCs2ArrayObject(array).countMatches(value, start, end));
    });
    handlers.set(Opcodes.ARRAY_FILL_SEQUENCE, ctx => {
        const count = ctx.popInt(), start = ctx.popInt(), first = ctx.popInt();
        popArray(ctx).fillSequence(first, start, count);
    });
    handlers.set(Opcodes.ARRAY_MAX_VALUE, ctx => {
        const array = popArray(ctx);
        const value = array.getAtOrDefault(array.getArgMax());
        if (array.valueType === "int") ctx.pushInt(value);
        else ctx.pushString(String(value));
    });
    handlers.set(Opcodes.ARRAY_JOIN, ctx => {
        const separator = ctx.popString();
        if (typeof separator !== "string") throw new TypeError("Invalid CS2 array join");
        ctx.pushString(popArray(ctx).join(separator));
    });
    handlers.set(Opcodes.ENUM_GETINPUTS, ctx => {
        const enumId = ctx.popInt(), inputType = ctx.popInt();
        const keys = ctx.loadEnum(enumId)?.keys ?? [];
        const array = createTypedArrayFromCode(inputType, keys.length);
        keys.forEach((key, index) => array.setAt(index, key));
        ctx.pushString(array);
    });
    handlers.set(Opcodes.ARRAY_NEW, ctx => {
        const capacity = ctx.popInt(), length = ctx.popInt(), typeCode = ctx.popInt();
        ctx.pushString(createTypedArrayFromCode(typeCode, length, capacity));
    });
    handlers.set(Opcodes.ARRAY_RESIZE, ctx => popArray(ctx).resize(ctx.popInt()));
    handlers.set(Opcodes.ARRAY_PUSH, ctx => {
        const value = popValue(ctx, ctx.popInt());
        popArray(ctx).push(value);
    });
    handlers.set(Opcodes.ARRAY_FILL, ctx => {
        const type = ctx.popInt(), count = ctx.popInt(), start = ctx.popInt();
        const value = popValue(ctx, type);
        popArray(ctx).fill(value, start, count);
    });
}
