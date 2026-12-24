// Adapted from TSPS 44103e05ee. See web/LICENSE-cache-model-reader.
export function markWidgetInteractionDirty(widget) {
    if (!widget) return;
    widget.__interactionRevision = ((widget.__interactionRevision ?? 0) | 0) + 1;
    widget.__interactionSnapshot = undefined;
}
