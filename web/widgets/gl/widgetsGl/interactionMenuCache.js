// Interaction fields used by the input canvas. Adapted from TSPS 44103e05ee.
export function getWidgetInteractionSnapshot(w, getWidgetFlags, flagsVersion) {
    const revision = w.__interactionRevision ?? 0;
    const cached = w.__interactionSnapshot;
    if (cached && cached.revision === revision && cached.flagsVersion === flagsVersion) return cached;
    const snapshot = {
        revision, flagsVersion,
        hasActions: !!w.actions?.some(Boolean),
        isPauseButtonWidget: (getWidgetFlags(w) & 1) !== 0,
    };
    w.__interactionSnapshot = snapshot;
    return snapshot;
}
