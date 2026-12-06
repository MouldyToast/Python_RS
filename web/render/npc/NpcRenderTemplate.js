// NpcInstance uses z for the second world tile coordinate in the WebGL client.
export function npcOwnerMapId(instance) {
    if (typeof instance.ownerMapId === "number") return instance.ownerMapId | 0;
    return ((instance.x >> 6) << 8) | (instance.z >> 6);
}
