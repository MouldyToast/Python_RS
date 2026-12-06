export function npcTypeHasModel(type) {
    const ids = type?.modelIds;
    return !!ids && ids.length > 0 && ids.every(id => id >= 0);
}
