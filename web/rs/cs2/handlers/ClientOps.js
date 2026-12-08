// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { Opcodes } from "../Opcodes.js";
import { isMobileClient, reportedClientType } from "../ClientType.js";

const FIXED_GAMEFRAME_ROOT = 548;
const OSM_SIMULATE_VARBIT = 6352;

function getSafeBounds(ctx) {
    return ctx.safeBounds ?? {minX: 0, minY: 0, maxX: ctx.canvasWidth, maxY: ctx.canvasHeight};
}


export function registerClientOps(handlers) {
    handlers.set(Opcodes.INV_GETOBJ, ctx => {
        const slot = ctx.popInt(), id = ctx.popInt();
        ctx.pushInt(ctx.context.getInventory?.(id)?.[slot]?.itemId ?? -1);
    });
    handlers.set(Opcodes.INV_GETNUM, ctx => {
        const slot = ctx.popInt(), id = ctx.popInt();
        ctx.pushInt(ctx.context.getInventory?.(id)?.[slot]?.count ?? 0);
    });
    handlers.set(Opcodes.INV_SIZE, ctx => {
        const id = ctx.popInt();
        ctx.pushInt(ctx.context.getInventorySize?.(id) ?? ctx.context.invTypeLoader?.load(id)?.size ?? 0);
    });
    handlers.set(Opcodes.KEYHELD, ctx => {
        const key = ctx.popInt();
        ctx.pushInt(ctx.context.isKeyHeld?.(key) ? 1 : 0);
    });
    handlers.set(Opcodes.SETSHIFTCLICKDROP, ctx => {
        const enabled = ctx.popInt() === 1;
        ctx.context.setShiftClickDrop?.(enabled);
    });
    handlers.set(Opcodes.SETSIMULATEDSHIFTACTIVE, ctx => {
        ctx.simulatedShiftActive = ctx.popInt() === 1;
    });
    handlers.set(Opcodes.GETTAPTODROP, ctx => ctx.pushInt(ctx.simulatedShiftActive ? 1 : 0));
    handlers.set(Opcodes.INV_TOTAL, ctx => {
        const itemId = ctx.popInt(), id = ctx.popInt();
        let count = 0;
        for (const item of ctx.context.getInventory?.(id) ?? []) {
            if (item?.itemId === itemId) count += item.count;
        }
        ctx.pushInt(count);
    });
    handlers.set(Opcodes.STAT, ctx => {
        const skillId = ctx.popInt();
        ctx.pushInt(ctx.context.getStat?.(skillId)?.level ?? 1);
    });
    handlers.set(Opcodes.STAT_BASE, ctx => {
        const skillId = ctx.popInt();
        ctx.pushInt(ctx.context.getStat?.(skillId)?.baseLevel ?? 1);
    });
    handlers.set(Opcodes.STAFFMODLEVEL, ctx => ctx.pushInt(0));
    handlers.set(Opcodes.MOBILE_KEYBOARDHIDE, ctx => ctx.context.hideMobileKeyboard?.());
    handlers.set(Opcodes.MAP_MEMBERS, ctx => ctx.pushInt(ctx.context.membersWorld === false ? 0 : 1));
    handlers.set(Opcodes.MOUSE_GETX, ctx => ctx.pushInt(Math.floor(ctx.context.getWidgetPointer?.()?.x ?? -1)));
    handlers.set(Opcodes.MOUSE_GETY, ctx => ctx.pushInt(Math.floor(ctx.context.getWidgetPointer?.()?.y ?? -1)));
    const getMinMenuSnapshot = ctx => ctx.context.getMinMenuSnapshot?.();
    handlers.set(Opcodes.MINIMENU_TYPE, ctx => ctx.pushInt(getMinMenuSnapshot(ctx)?.type ?? 0));
    handlers.set(Opcodes.MINIMENU_ENTRY, ctx => {
        const snapshot = getMinMenuSnapshot(ctx);
        ctx.pushString(snapshot?.option ?? "");
        ctx.pushString(snapshot?.target ?? "");
    });
    handlers.set(Opcodes.MINIMENU_ISOPEN, ctx => ctx.pushInt(ctx.context.isMinMenuOpen?.() ? 1 : 0));
    handlers.set(Opcodes.MINIMENU_FINDCOMPONENT, ctx => ctx.pushInt(getMinMenuSnapshot(ctx)?.hasComponentHover ? 1 : 0));
    handlers.set(Opcodes.MINIMENU_NUMOPS, ctx => ctx.pushInt(getMinMenuSnapshot(ctx)?.numOps ?? 0));
    handlers.set(Opcodes.REBOOTTIMER, ctx => ctx.pushInt(ctx.context.rebootTimer ?? 0));
    handlers.set(Opcodes.CLIENTCLOCK, (ctx) => {
        ctx.pushInt(ctx.getClientClock());
    });

    handlers.set(Opcodes.COORD, ctx => {
        const position = ctx.context.getPlayerPosition?.();
        ctx.pushInt(position ? (position.level << 28) | (position.x << 14) | position.z : -1);
    });

    handlers.set(Opcodes.COORDX, (ctx) => {
        const packed = ctx.intStack[--ctx.intStackSize];
        ctx.pushInt((packed >> 14) & 0x3fff);
    });

    handlers.set(Opcodes.COORDY, (ctx) => {
        const packed = ctx.intStack[--ctx.intStackSize];
        ctx.pushInt(packed & 0x3fff);
    });

    handlers.set(Opcodes.COORDZ, ctx => ctx.pushInt((ctx.popInt() >> 28) & 3));

    handlers.set(Opcodes.GETWINDOWMODE, (ctx) => {
        // Fixed mode is a property of the active gameframe, so the root wins over
        // the local preference (the settings layout dropdown reads this back).
        const root = ctx.widgetManager.rootInterface;
        if (root === FIXED_GAMEFRAME_ROOT) {
            ctx.pushInt(1);
            return;
        }
        const mode = ctx.windowMode ?? 2;
        ctx.pushInt(mode);
    });

    handlers.set(Opcodes.SAFEAREA_GETMINX, (ctx) => {
        ctx.pushInt(getSafeBounds(ctx).minX | 0);
    });

    handlers.set(Opcodes.SAFEAREA_GETMINY, (ctx) => {
        ctx.pushInt(getSafeBounds(ctx).minY | 0);
    });

    handlers.set(Opcodes.SAFEAREA_GETMAXX, (ctx) => {
        ctx.pushInt(getSafeBounds(ctx).maxX | 0);
    });

    handlers.set(Opcodes.SAFEAREA_GETMAXY, (ctx) => {
        ctx.pushInt(getSafeBounds(ctx).maxY | 0);
    });

    handlers.set(Opcodes.SOUND_SYNTH, (ctx) => {
        const delay = ctx.intStack[--ctx.intStackSize];
        const loops = ctx.intStack[--ctx.intStackSize];
        const soundId = ctx.intStack[--ctx.intStackSize];
        if (loops !== 0) ctx.playSoundEffect?.(soundId, delay, loops - 1);
    });

    handlers.set(Opcodes.ON_MOBILE, ctx => {
        const simulated = ctx.varManager.getVarbit(OSM_SIMULATE_VARBIT) === 1;
        ctx.pushInt(simulated || isMobileClient(ctx.widgetManager.rootInterface) ? 1 : 0);
    });

    handlers.set(Opcodes.CLIENTTYPE, ctx => {
        ctx.pushInt(reportedClientType(ctx.widgetManager.rootInterface));
    });

    handlers.set(Opcodes.MES, ctx => {
        const text = ctx.stringStack[--ctx.stringStackSize];
        ctx.context.getChatHistory?.()?.addMessage(0, text);
    });

    handlers.set(Opcodes.MES_TYPED, ctx => {
        const text = ctx.stringStack[--ctx.stringStackSize];
        const type = ctx.popInt();
        ctx.context.getChatHistory?.()?.addMessage(type, text);
    });
}
