// The revision 243 chatbox consumes four integers and four strings per history lookup.
import { listHasPlayer } from "../SocialSort.js";
import { Opcodes } from "../Opcodes.js";

function pushHistory(ctx, identifier, message) {
    ctx.pushInt(identifier ?? -1);
    ctx.pushInt(message?.cycle ?? 0);
    ctx.pushString(message?.sender ?? "");
    ctx.pushString(message?.prefix ?? "");
    ctx.pushString(message?.text ?? "");
    const sender = message?.sender;
    const {friendList, ignoreList} = ctx.context;
    const senderStatus = listHasPlayer(friendList, sender) ? 1 : listHasPlayer(ignoreList, sender) ? 2 : 0;
    ctx.pushInt(senderStatus);
    ctx.pushString(""); // Timestamp display defaults to off.
    ctx.pushInt(message ? Math.floor(message.timestamp / 1000) : 0);
}

export function registerChatOps(handlers) {
    handlers.set(Opcodes.CHAT_SENDPUBLIC, ctx => {
        const message = ctx.popString();
        const chatType = ctx.popInt();
        const text = chatType === 2 && message?.startsWith("/") ? message.slice(1) : message;
        if (text?.trim()) {
            ctx.context.sendChat?.(text, chatType === 2 ? "friends_chat" : "public", chatType);
            ctx.varManager.setVarcString(335, "");
        }
    });
    handlers.set(Opcodes.DOCHEAT, ctx => {
        const command = ctx.popString()?.trim();
        // Script 73 strips the prefix. TSPS restores it for the command route through chat.
        if (!command) return;
        if (command.toLowerCase() === "displayfps") ctx.context.toggleDisplayFps?.();
        ctx.context.sendChat?.("::" + command, "public", 0);
    });
    handlers.set(Opcodes.CHAT_SETTIMESTAMPS, ctx => { ctx.context.chatTimestampMode = ctx.popInt(); });
    handlers.set(Opcodes.CHAT_GETTIMESTAMPS, ctx => ctx.pushInt(ctx.context.chatTimestampMode ?? 0));
    handlers.set(Opcodes.CHAT_PLAYERNAME, ctx => ctx.pushString(ctx.context.getLocalPlayerName?.() ?? ""));
    handlers.set(Opcodes.CHAT_SETMESSAGEFILTER, ctx => {
        ctx.context.messageFilter = ctx.popString().toLowerCase().trim();
    });
    handlers.set(Opcodes.CHAT_GETMESSAGEFILTER, ctx => ctx.pushString(ctx.context.messageFilter ?? ""));
    handlers.set(Opcodes.CHAT_GETFILTER_PUBLIC, ctx => ctx.pushInt(ctx.context.publicChatMode ?? 0));
    handlers.set(Opcodes.CHAT_GETFILTER_PRIVATE, ctx => ctx.pushInt(ctx.context.privateChatMode ?? 0));
    handlers.set(Opcodes.CHAT_GETFILTER_TRADE, ctx => ctx.pushInt(ctx.context.tradeChatMode ?? 0));
    const historyByTypeAndLine = ctx => {
        ctx.intStackSize -= 2;
        const type = ctx.intStack[ctx.intStackSize];
        const line = ctx.intStack[ctx.intStackSize + 1];
        const message = ctx.context.getChatHistory?.()?.getFullByTypeAndLine(type, line);
        pushHistory(ctx, message?.uid, message);
    };
    const historyByUid = ctx => {
        const uid = ctx.popInt();
        const message = ctx.context.getChatHistory?.()?.getByUid(uid);
        pushHistory(ctx, message?.type, message);
    };
    handlers.set(Opcodes.CHAT_GETHISTORY_BYTYPEANDLINE, historyByTypeAndLine);
    handlers.set(Opcodes.CHAT_GETHISTORYEX_BYTYPEANDLINE, historyByTypeAndLine);
    handlers.set(Opcodes.CHAT_GETHISTORY_BYUID, historyByUid);
    handlers.set(Opcodes.CHAT_GETHISTORYEX_BYUID, historyByUid);
    handlers.set(Opcodes.CHAT_GETHISTORYLENGTH, ctx => {
        const type = ctx.popInt();
        ctx.pushInt(ctx.context.getChatHistory?.()?.getLength(type) ?? 0);
    });
    handlers.set(Opcodes.CHAT_GETNEXTUID, ctx => {
        const uid = ctx.popInt();
        ctx.pushInt(ctx.context.getChatHistory?.()?.getNextUid(uid) ?? -1);
    });
    handlers.set(Opcodes.CHAT_GETPREVUID, ctx => {
        const uid = ctx.popInt();
        ctx.pushInt(ctx.context.getChatHistory?.()?.getPrevUid(uid) ?? -1);
    });
}
