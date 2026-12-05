// The worker URL and pose caches share the full rendered appearance identity.
export function getCacheKey(player, equipment = player.equipment ?? "default") {
    return player.design ? equipment + "~" + player.design : equipment;
}
