// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
export function resolveSceneRenderSize(width, height, scale) {
    return {
        width: Math.max(1, Math.round(Math.max(1, width) * scale)),
        height: Math.max(1, Math.round(Math.max(1, height) * scale)),
    };
}
