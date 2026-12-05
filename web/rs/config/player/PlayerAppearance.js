// The worker URL and pose caches share the full rendered appearance identity.
export function getCacheKey(player, equipment = player.equipment ?? "default") {
    if (player.npcTransformationId === -1) return null; // Observer sees no active morph.
    if (player.npcTransformationId !== undefined) return "npc-" + player.npcTransformationId;
    return player.design ? equipment + "~" + player.design : equipment;
}
