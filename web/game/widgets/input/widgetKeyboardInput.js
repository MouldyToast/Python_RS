// The manager's mounted groups exclude interfaces loaded solely for CS2 lookup.
export async function processWidgetKeyboardInput(client, keyEvents) {
    const manager = client.widgetManager;
    if (!manager?.root) return;
    const widgets = new Map();
    for (const group of manager.groups.values()) {
        for (const widget of group.widgets.values()) {
            if (widget.onKey && !manager.isEffectivelyHidden(widget.uid)) widgets.set(widget.uid, widget);
        }
    }
    for (const keyEvent of keyEvents) {
        for (const widget of widgets.values()) {
            if (manager.getWidgetByUid(widget.uid) !== widget || !widget.onKey) continue;
            await client.executeScriptListener(widget, widget.onKey, keyEvent, undefined, "onKey");
        }
    }
}
