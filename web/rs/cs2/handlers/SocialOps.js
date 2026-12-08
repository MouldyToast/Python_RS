// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { Opcodes } from "../Opcodes.js";

export function registerSocialOps(handlers) {
    handlers.set(Opcodes.FRIENDSCHAT_SORT, ctx => ctx.context.sortFriendsChat?.(ctx.friendsChatSort));
    handlers.set(Opcodes.FRIENDSCHAT_SORT_RESET, ctx => { ctx.friendsChatSort = []; });
    handlers.set(Opcodes.FRIEND_COUNT, ctx => ctx.pushInt(ctx.context.friendList?.length ?? 0));
    handlers.set(Opcodes.CLAN_GETCHATCOUNT, ctx => ctx.pushInt(ctx.context.clanMembers?.length ?? 0));
    handlers.set(Opcodes.CLAN_GETCHATRANK, ctx => ctx.pushInt(ctx.context.clanRank ?? 0));
    handlers.set(Opcodes.CLAN_GETCHATMINKICK, ctx => ctx.pushInt(ctx.context.friendsChatMinKick ?? 0));
    handlers.set(Opcodes.CLAN_GETCHATDISPLAYNAME, ctx => ctx.pushString(ctx.context.clanName ?? ""));
    handlers.set(Opcodes.CLAN_GETCHATOWNERNAME, ctx => ctx.pushString(ctx.context.clanOwner ?? ""));
}
