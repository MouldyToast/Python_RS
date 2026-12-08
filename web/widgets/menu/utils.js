// Inventory entries from TSPS deriveMenuEntriesForWidget.
export function getWidgetTargetLabel(widget) {
    return (widget.opBase || widget.dataText || "").replace(/<[^>]*>/g, "").trim();
}

export function deriveMenuEntriesForWidget(manager, widget, selection) {
    if (selection) {
        const target = getWidgetTargetLabel(widget);
        return target ? [{option: "Use", op: 0, target: `${selection.name} -> ${target}`}] : [];
    }
    const flags = manager.getWidgetFlags(widget);
    const mask = manager.getWidgetOpMask(widget) | (flags >>> 1);
    const priority = widget.targetPriority ?? 4;
    const entries = widget.actions.flatMap((option, index) => option && (mask & (1 << index))
        ? [{option, op: index + 1, lowPriority: index > priority}]
        : []);
    const verb = widget.targetVerb?.trim();
    if (verb && ((flags >>> 11) & 0x3f) &&
        !entries.some(({option}) => option.toLowerCase() === verb.toLowerCase())) {
        const after = entries.findIndex(entry => entry.lowPriority);
        entries.splice(after < 0 ? entries.length : after, 0, {option: verb, op: 0});
    }
    return entries;
}
