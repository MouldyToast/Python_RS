// Cache shortcut modifiers and OSRS Escape key mapping follow TSPS.
export function processWidgetShortcutInput(manager, event, handleAction) {
    if (event.key !== "Escape" || event.repeat) return;
    const mask = Number(event.ctrlKey) | (Number(event.altKey) << 1) | (Number(event.shiftKey) << 2);
    for (const widget of manager.root?.widgets.values() ?? []) {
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
