// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { Opcodes } from "../Opcodes.js";

export function registerClanOps(handlers) {
    for (const [listened, affined, select, key] of [
        [Opcodes.ACTIVECLANSETTINGS_FIND_LISTENED, Opcodes.ACTIVECLANSETTINGS_FIND_AFFINED, "selectClanSettings", "clanSettings"],
        [Opcodes.ACTIVECLANCHANNEL_FIND_LISTENED, Opcodes.ACTIVECLANCHANNEL_FIND_AFFINED, "selectClanChannel", "clanChannel"],
    ]) {
        handlers.set(listened, ctx => {
            ctx[select]?.(true);
            ctx.pushInt(ctx[key] ? 1 : 0);
        });
        handlers.set(affined, ctx => {
            const type = ctx.popInt();
            ctx[select]?.(false, type);
            ctx.pushInt(ctx[key] ? 1 : 0);
        });
    }
    handlers.set(Opcodes.ACTIVECLANSETTINGS_GETCLANNAME, ctx => ctx.pushString(ctx.clanSettings?.name ?? ""));
    handlers.set(Opcodes.ACTIVECLANSETTINGS_GETAFFINEDSLOT, ctx => {
        const name = ctx.popString();
        ctx.pushInt(name ? ctx.clanSettings?.memberNames?.indexOf(name) ?? -1 : -1);
    });
    handlers.set(Opcodes.ACTIVECLANSETTINGS_GETAFFINEDRANK, ctx => {
        const slot = ctx.popInt();
        ctx.pushInt(ctx.clanSettings?.memberRanks?.[slot] ?? 0);
    });
    handlers.set(Opcodes.ACTIVECLANCHANNEL_GETCLANNAME, ctx => ctx.pushString(ctx.clanChannel?.name ?? ""));
    handlers.set(Opcodes.ACTIVECLANCHANNEL_GETRANKKICK, ctx => ctx.pushInt(ctx.clanChannel?.rankKick ?? 0));
    handlers.set(Opcodes.ACTIVECLANCHANNEL_GETUSERRANK, ctx => {
        const slot = ctx.popInt();
        ctx.pushInt(ctx.clanChannel?.userRanks?.[slot] ?? 0);
    });
    handlers.set(Opcodes.ACTIVECLANCHANNEL_GETUSERSLOT, ctx => {
        const name = ctx.popString()?.toLowerCase();
        ctx.pushInt(name ? ctx.clanChannel?.userNames?.findIndex(user => user.toLowerCase() === name) ?? -1 : -1);
    });
}
