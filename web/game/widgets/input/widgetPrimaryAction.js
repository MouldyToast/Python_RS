// Cache widget operation ordering adapted from TSPS.
export function getInventoryOperations(manager, widget) {
    const mask = manager.getWidgetOpMask(widget) | (manager.getWidgetFlags(widget) >>> 1);
    const priority = widget.targetPriority ?? 4;
    return widget.actions.flatMap((option, index) => option && (mask & (1 << index))
        ? [{option, op: index + 1, lowPriority: index > priority}]
        : []);
}
