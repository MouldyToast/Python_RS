// Cache lookup paths adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { Opcodes } from "../Opcodes.js";

export function registerConfigOps(handlers) {
    handlers.set(Opcodes.MEC_TEXT, ctx => {
        const id = ctx.popInt();
        ctx.pushString(ctx.context.mapElementTypeLoader?.load(id)?.name ?? "");
    });
    for (const [opcode, field, fallback] of [
        [Opcodes.MEC_TEXTSIZE, "textSize", 0], [Opcodes.MEC_CATEGORY, "category", -1], [Opcodes.MEC_SPRITE, "spriteId", -1],
    ]) handlers.set(opcode, ctx => {
        const id = ctx.popInt();
        ctx.pushInt(ctx.context.mapElementTypeLoader?.load(id)?.[field] ?? fallback);
    });
    handlers.set(Opcodes.OC_IOP, ctx => {
        const op = ctx.popInt(), itemId = ctx.popInt();
        ctx.pushString(ctx.context.objTypeLoader?.load(itemId)?.inventoryActions?.[op - 1] ?? "");
    });
    handlers.set(Opcodes.OC_ISUBOP, ctx => {
        const sub = ctx.popInt(), op = ctx.popInt(), itemId = ctx.popInt();
        ctx.pushString(ctx.context.objTypeLoader?.load(itemId)?.subops?.[op - 1]?.[sub - 1] ?? "");
    });
    handlers.set(Opcodes.OC_SHIFTCLICKIOP, ctx => {
        const itemId = ctx.popInt();
        const index = ctx.context.objTypeLoader?.load(itemId)?.getShiftClickIndex() ?? -1;
        ctx.pushInt(index < 0 ? -1 : index + 1);
    });
    handlers.set(Opcodes.OC_NAME, ctx => {
        const itemId = ctx.popInt();
        ctx.pushString(ctx.context.objTypeLoader?.load(itemId)?.name ?? "null");
    });
    handlers.set(Opcodes.OC_STACKABLE, ctx => {
        const itemId = ctx.popInt();
        ctx.pushInt(Number(ctx.context.objTypeLoader?.load(itemId)?.stackability === 1));
    });
    handlers.set(Opcodes.OC_UNCERT, ctx => {
        const itemId = ctx.popInt();
        const obj = ctx.context.objTypeLoader?.load(itemId);
        const noted = obj && obj.noteTemplate !== -1 && obj.note >= 0;
        ctx.pushInt(noted ? obj.note : itemId);
    });
    handlers.set(Opcodes.OC_UNPLACEHOLDER, ctx => {
        const id = ctx.popInt();
        const obj = ctx.context.objTypeLoader?.load(id);
        ctx.pushInt(obj?.placeholderTemplate >= 0 && obj.placeholder >= 0 ? obj.placeholder : id);
    });
    handlers.set(Opcodes.OC_MEMBERS, ctx => {
        const itemId = ctx.popInt();
        ctx.pushInt(ctx.context.objTypeLoader?.load(itemId)?.isMembers ? 1 : 0);
    });
    handlers.set(Opcodes.OC_PARAM, ctx => {
        const paramId = ctx.popInt(), itemId = ctx.popInt();
        const param = ctx.paramTypeLoader.load(paramId);
        const value = ctx.context.objTypeLoader?.load(itemId)?.params?.get(paramId);
        if (param?.isString()) ctx.pushString(typeof value === "string" ? value : param.defaultString || "");
        else ctx.pushInt(typeof value === "number" ? value : param?.defaultInt ?? 0);
    });
    handlers.set(Opcodes.STRUCT_PARAM, ctx => {
        const paramId = ctx.intStack[--ctx.intStackSize];
        const structId = ctx.intStack[--ctx.intStackSize];
        const param = ctx.paramTypeLoader.load(paramId);
        const value = ctx.structTypeLoader.load(structId)?.params?.get(paramId);
        if (param?.isString()) ctx.pushString(typeof value === "string" ? value : param.defaultString || "");
        else ctx.pushInt(typeof value === "number" ? value : param?.defaultInt ?? 0);
    });

    handlers.set(Opcodes.ENUM, ctx => {
        const key = ctx.intStack[--ctx.intStackSize];
        const enumId = ctx.intStack[--ctx.intStackSize];
        const outputType = ctx.intStack[--ctx.intStackSize];
        ctx.intStackSize--; // Input type.
        const type = ctx.loadEnum(enumId);
        const index = type?.keys?.indexOf(key) ?? -1;
        if (outputType === 115) ctx.pushString(type?.stringValues?.[index] ?? type?.defaultString ?? "null");
        else ctx.pushInt(type?.intValues?.[index] ?? type?.defaultInt ?? 0);
    });

    handlers.set(Opcodes.ENUM_GETOUTPUTCOUNT, ctx => {
        const id = ctx.intStack[--ctx.intStackSize];
        ctx.pushInt(ctx.loadEnum(id)?.outputCount ?? 0);
    });
}
