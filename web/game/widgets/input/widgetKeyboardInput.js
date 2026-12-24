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

export async function prepareWidgetKeyListeners(group, loader, ids) {
    const scripts = group.keyScripts ??= new Map();
    const listeners = ids ?? [...group.widgets.values()].map(widget => widget.onKey?.[0]);
    const missing = [...new Set(listeners.filter(id => id > 0 && !scripts.has(id)))];
    if (!missing.length) return scripts;
    // The browser's cache reads are asynchronous. Keep the resolved CS2
    // dependencies with the widget group so a key can run without cache I/O.
    for (const [id, script] of await loader.prepareScripts(missing)) scripts.set(id, script);
    return scripts;
}

// The manager's mounted groups exclude interfaces loaded solely for CS2 lookup.
export async function processWidgetKeyboardInput(client, keyEvents) {
    const manager = client.widgetManager;
    if (!manager?.root) return;
    if (keyEvents.some(event => !event.keyUp && event.keyTyped === 13) &&
        client.cs2Vm.varManager.getVarbit(VARBIT_KEYBINDING_ESC_TO_CLOSE) !== 0 &&
        hasOpenModal(manager)) {
        client.closeModal?.();
        return;
    }
    const request = manager.rootRequest;
    const widgets = new Map();
    for (const group of manager.groups.values()) {
        for (const widget of group.widgets.values()) {
            if ((widget.onKey || widget.onKeyDown || widget.onKeyUp) && !manager.isEffectivelyHidden(widget.uid)) widgets.set(widget.uid, widget);
        }
    }
    for (const keyEvent of keyEvents) {
        const type = keyEvent.keyUp ? "onKeyUp" : "onKeyDown";
        for (const widget of widgets.values()) {
            const group = manager.groups.get(widget.groupId);
            const mount = group?.mountId;
            if (request !== manager.rootRequest || !group || manager.getWidgetByUid(widget.uid) !== widget) continue;
            if (keyEvent.keyTyped >= 0 && widget[type]) {
                client.widgetKeyControlDown = keyEvent.ctrlKey;
                try {
                    await client.executeScriptListener(widget, widget[type], {
                        keyTyped: keyEvent.keyTyped, keyPressed: 0,
                    }, undefined, type);
                } finally {
                    client.widgetKeyControlDown = false;
                }
            }
            if (keyEvent.keyUp) continue;
            const listener = widget.onKey;
            if (request !== manager.rootRequest || group.mountId !== mount ||
                manager.groups.get(widget.groupId) !== group || manager.getWidgetByUid(widget.uid) !== widget ||
                !(listener?.[0] > 0)) continue;
            let scripts = group.keyScripts;
            if (!scripts?.has(listener[0])) {
                scripts = await prepareWidgetKeyListeners(group, client.clientScripts, [listener[0]]).catch(() => undefined);
                if (request !== manager.rootRequest || group.mountId !== mount ||
                    manager.groups.get(widget.groupId) !== group || manager.getWidgetByUid(widget.uid) !== widget ||
                    widget.onKey !== listener) continue;
            }
            const result = client.runWidgetListener(widget, listener, keyEvent, scripts, "onKey");
            if (result instanceof Promise) await result;
        }
    }
}
