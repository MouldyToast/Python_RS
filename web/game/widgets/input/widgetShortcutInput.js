// Cache shortcut modifiers and OSRS Escape key mapping follow TSPS.
export function processWidgetShortcutInput(manager, event, handleAction, vm) {
    if (event.key !== "Escape" || event.repeat) return;
    const mask = Number(event.ctrlKey) | (Number(event.altKey) << 1) | (Number(event.shiftKey) << 2);
    for (const widget of [...manager.groups.values()].flatMap(group => [...group.widgets.values()])) {
        const {widgetKeyInputMode: mode, widgetKeyInputTarget: target} = vm ?? {};
        const component = widget.fileId === -1 ? widget.parentUid ?? widget.uid : widget.uid;
        if (mode === 1 || (mode === 2 && component >>> 16 !== target) || (mode === 3 && component !== target)) continue;
        if (!widget.hasKeyBindings || manager.isEffectivelyHidden(widget.uid)) continue;
        for (const binding of widget.opKeys ?? []) {
            if (!binding) continue;
            const matched = binding.keyChars.some((key, index) => {
                const modifiers = binding.keyCodes[index];
                return key === 13 && (!(modifiers & 8) || !mask) && (mask & (modifiers & 7)) === (modifiers & 7);
            });
            if (matched) {
                event.preventDefault();
                handleAction(widget, binding.opIndex);
                return;
            }
        }
    }
}
