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
    const {friendList, ignoreList} = ctx.getChatContacts?.() ?? ctx;
    const senderStatus = listHasPlayer(friendList, sender) ? 1 : listHasPlayer(ignoreList, sender) ? 2 : 0;
    ctx.pushInt(senderStatus);
    ctx.pushString(""); // Timestamp display defaults to off.
    ctx.pushInt(message ? Math.floor(message.timestamp / 1000) : 0);
}

export function registerChatOps(handlers) {
    handlers.set(Opcodes.CHAT_SETFILTER, ctx => {
        ctx.intStackSize -= 3;
        ctx.publicChatMode = ctx.intStack[ctx.intStackSize];
        const privateMode = ctx.intStack[ctx.intStackSize + 1];
        ctx.privateChatMode = privateMode >= 0 && privateMode <= 2 ? privateMode : 1;
        ctx.tradeChatMode = ctx.intStack[ctx.intStackSize + 2];
        ctx.sendChatFilter?.(ctx.publicChatMode, ctx.privateChatMode, ctx.tradeChatMode);
    });
    handlers.set(Opcodes.CHAT_SENDPUBLIC, ctx => {
        const message = ctx.popString();
        const chatType = ctx.popInt();
        const text = chatType === 2 && message?.startsWith("/") ? message.slice(1) : message;
        if (text?.trim()) {
            ctx.sendChat?.(text, chatType === 2 ? "friends_chat" : "public", chatType);
            ctx.varManager.setVarcString(335, "");
        }
    });
    handlers.set(Opcodes.DOCHEAT, ctx => {
        const command = ctx.popString()?.trim();
        // Script 73 strips the prefix. TSPS restores it for the command route through chat.
        if (!command) return;
        if (command.toLowerCase() === "displayfps") ctx.toggleDisplayFps?.();
        ctx.sendChat?.("::" + command, "public", 0);
    });
    handlers.set(Opcodes.CHAT_SETTIMESTAMPS, ctx => { ctx.chatTimestampMode = ctx.popInt(); });
    handlers.set(Opcodes.CHAT_GETTIMESTAMPS, ctx => ctx.pushInt(ctx.chatTimestampMode ?? 0));
    handlers.set(Opcodes.CHAT_PLAYERNAME, ctx => ctx.pushString(ctx.getLocalPlayerName?.() ?? ""));
    handlers.set(Opcodes.CHAT_SETMESSAGEFILTER, ctx => {
        ctx.messageFilter = ctx.popString().toLowerCase().trim();
    });
    handlers.set(Opcodes.CHAT_GETMESSAGEFILTER, ctx => ctx.pushString(ctx.messageFilter ?? ""));
    handlers.set(Opcodes.CHAT_GETFILTER_PUBLIC, ctx => ctx.pushInt(ctx.publicChatMode ?? 0));
    handlers.set(Opcodes.CHAT_GETFILTER_PRIVATE, ctx => ctx.pushInt(ctx.privateChatMode ?? 0));
    handlers.set(Opcodes.CHAT_GETFILTER_TRADE, ctx => ctx.pushInt(ctx.tradeChatMode ?? 0));
    const historyByTypeAndLine = ctx => {
        ctx.intStackSize -= 2;
        const type = ctx.intStack[ctx.intStackSize];
        const line = ctx.intStack[ctx.intStackSize + 1];
        const message = ctx.getChatHistory?.()?.getFullByTypeAndLine(type, line);
        pushHistory(ctx, message?.uid, message);
    };
    const historyByUid = ctx => {
        const uid = ctx.popInt();
        const message = ctx.getChatHistory?.()?.getByUid(uid);
        pushHistory(ctx, message?.type, message);
    };
    handlers.set(Opcodes.CHAT_GETHISTORY_BYTYPEANDLINE, historyByTypeAndLine);
    handlers.set(Opcodes.CHAT_GETHISTORYEX_BYTYPEANDLINE, historyByTypeAndLine);
    handlers.set(Opcodes.CHAT_GETHISTORY_BYUID, historyByUid);
    handlers.set(Opcodes.CHAT_GETHISTORYEX_BYUID, historyByUid);
    handlers.set(Opcodes.CHAT_GETHISTORYLENGTH, ctx => {
        const type = ctx.popInt();
        ctx.pushInt(ctx.getChatHistory?.()?.getLength(type) ?? 0);
    });
    handlers.set(Opcodes.CHAT_GETNEXTUID, ctx => {
        const uid = ctx.popInt();
        ctx.pushInt(ctx.getChatHistory?.()?.getNextUid(uid) ?? -1);
    });
    handlers.set(Opcodes.CHAT_GETPREVUID, ctx => {
        const uid = ctx.popInt();
        ctx.pushInt(ctx.getChatHistory?.()?.getPrevUid(uid) ?? -1);
    });
}
