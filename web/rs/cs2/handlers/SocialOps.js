// Adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
import { Opcodes } from "../Opcodes.js";

export function registerSocialOps(handlers) {
    handlers.set(Opcodes.FRIENDSCHAT_SORT, ctx => ctx.sortFriendsChat?.(ctx.friendsChatSort));
    handlers.set(Opcodes.FRIENDSCHAT_SORT_RESET, ctx => { ctx.friendsChatSort = []; });
    handlers.set(Opcodes.FRIEND_COUNT, ctx => ctx.pushInt(ctx.friendList?.length ?? 0));
    handlers.set(Opcodes.CLAN_GETCHATCOUNT, ctx => ctx.pushInt(ctx.clanMembers?.length ?? 0));
    handlers.set(Opcodes.CLAN_GETCHATRANK, ctx => ctx.pushInt(ctx.clanRank ?? 0));
    handlers.set(Opcodes.CLAN_GETCHATMINKICK, ctx => ctx.pushInt(ctx.friendsChatMinKick ?? 0));
    handlers.set(Opcodes.CLAN_GETCHATDISPLAYNAME, ctx => ctx.pushString(ctx.clanName ?? ""));
    handlers.set(Opcodes.CLAN_GETCHATOWNERNAME, ctx => ctx.pushString(ctx.clanOwner ?? ""));
}
