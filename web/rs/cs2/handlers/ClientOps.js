// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { Opcodes } from "../Opcodes.js";
import { isMobileClient, reportedClientType } from "../ClientType.js";

const FIXED_GAMEFRAME_ROOT = 548;
const OSM_SIMULATE_VARBIT = 6352;

function getSafeBounds(ctx) {
    return ctx.safeBounds ?? {minX: 0, minY: 0, maxX: ctx.canvasWidth, maxY: ctx.canvasHeight};
}


export function registerClientOps(handlers) {
    handlers.set(Opcodes.CLIENTCLOCK, (ctx) => {
        ctx.pushInt(ctx.getClientClock());
    });

    handlers.set(Opcodes.COORDX, (ctx) => {
        const packed = ctx.intStack[--ctx.intStackSize];
        ctx.pushInt((packed >> 14) & 0x3fff);
    });

    handlers.set(Opcodes.COORDY, (ctx) => {
        const packed = ctx.intStack[--ctx.intStackSize];
        ctx.pushInt(packed & 0x3fff);
    });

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
        ctx.addChatMessage?.(0, text);
    });
}
