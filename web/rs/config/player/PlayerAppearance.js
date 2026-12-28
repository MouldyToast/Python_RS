// The native bridge omits default design fields and sends decoded equipment IDs.
export function getAppearance(player) {
    if (!player) return;
    const [gender, kits, colors] = player.design?.split("~") ?? [];
    return {
        gender: Number(gender ?? 0),
        npcTransformationId: player.npcTransformationId,
        kits: kits?.split(",").map(Number) ?? [0, 10, 18, 26, 33, 36, 42],
        colors: colors?.split(",").map(Number) ?? [0, 0, 0, 0, 0],
        equip: player.equipment?.split(",").map(Number) ?? [],
    };
}

// The worker URL and pose caches share the full rendered appearance identity.
export function getCacheKey(player, equipment = player.equipment ?? "default") {
    if (player.npcTransformationId === -1) return null; // Observer sees no active morph.
    if (player.npcTransformationId !== undefined) return "npc-" + player.npcTransformationId;
    return player.design ? equipment + "~" + player.design : equipment;
}
