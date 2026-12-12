export function resolveMapLoadingPadding(client, horizonPadding) {
    return Math.max(client.expandedMapLoading | 0, horizonPadding);
}
