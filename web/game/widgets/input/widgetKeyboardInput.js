const VARBIT_KEYBINDING_ESC_TO_CLOSE = 4681;
const ESC_IGNORED_MESLAYER_MODES = new Set([11, 14, 17, 18]);

export function escapeLeavesSidePanel(client) {
    const vars = client.cs2Vm.varManager;
    return ESC_IGNORED_MESLAYER_MODES.has(vars.getVarcInt(5)) ||
        (vars.getVarbit(VARBIT_KEYBINDING_ESC_TO_CLOSE) !== 0 && hasOpenModal(client.widgetManager));
}

export function hasOpenModal(manager) {
    return [...manager.interfaceParents.values()].some(parent => parent.type === 0 || parent.type === 3);
}

// The manager's mounted groups exclude interfaces loaded solely for CS2 lookup.
export async function processWidgetKeyboardInput(client, keyEvents) {
    const manager = client.widgetManager;
    if (!manager?.root) return;
    if (keyEvents.some(event => event.keyTyped === 13) &&
        client.cs2Vm.varManager.getVarbit(VARBIT_KEYBINDING_ESC_TO_CLOSE) !== 0 &&
        hasOpenModal(manager)) {
        client.closeModal?.();
        return;
    }
    const widgets = new Map();
    for (const group of manager.groups.values()) {
        for (const widget of group.widgets.values()) {
            if (widget.onKey && !manager.isEffectivelyHidden(widget.uid)) widgets.set(widget.uid, widget);
        }
    }
    for (const keyEvent of keyEvents) {
        for (const widget of widgets.values()) {
            if (manager.getWidgetByUid(widget.uid) !== widget || !widget.onKey) continue;
            await client.runWidgetListener(widget, widget.onKey, keyEvent, undefined, "onKey");
        }
    }
}
