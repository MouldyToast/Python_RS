// Adapted from TSPS 6fedb26fc. See web/LICENSE-cache-model-reader.
import { shouldTransmitAction } from "../../widgets/WidgetFlags.js";

export function resolveDynamicWidgetParentId(widgetManager, widget) {
    // A child inside another dynamic layer still names the static component.
    if (widget.id > 0 && widget.id !== widget.uid) return widget.id;
    if (widget.parentUid > 0) return widget.parentUid;
    const canonical = widgetManager?.getWidgetByUid?.(widget.uid);
    if (canonical?.parentUid > 0) return canonical.parentUid;
    if (canonical?.id > 0) return canonical.id;
    const slot = widget.childIndex ?? canonical?.childIndex;
    if (!(slot >= 0)) return;
    const groupId = widget.groupId ?? canonical?.groupId ?? (widget.uid >>> 16);
    for (const parent of widgetManager?.groups?.get(groupId)?.widgets.values() ?? []) {
        const child = parent.children?.[slot];
        if (child && (child === widget || child === canonical || child.uid === widget.uid)) return parent.uid;
    }
}

export function resolveWidgetIdentifiers(widgetManager, widget) {
    if (!widget) return;
    if (widget.fileId === -1) {
        const widgetId = resolveDynamicWidgetParentId(widgetManager, widget);
        if (widgetId !== undefined) return {widgetId, groupId: widgetId >>> 16, childId: widgetId & 65535};
    }
    if (widget.groupId == null && widget.uid == null) return;
    const groupId = widget.groupId ?? (widget.uid >>> 16);
    const childId = widget.fileId >= 0 ? widget.fileId : widget.uid & 65535;
    return {widgetId: (groupId << 16) | childId, groupId, childId};
}

export function resolveTransmitFlagWidget(widgetManager, eventWidget, {slot, widgetId}) {
    if (slot == null || slot < 0 || (eventWidget.fileId === -1 && eventWidget.childIndex === slot)) return eventWidget;
    const child = widgetManager?.getWidgetByUid?.(widgetId)?.children?.[slot];
    if (child?.fileId === -1 && child.childIndex === slot) return child;
    return {id: widgetId, childIndex: slot, flags: 0};
}

export function triggeredOpPayload(widgetManager, widget, opIndex) {
    const ids = resolveWidgetIdentifiers(widgetManager, widget);
    if (!ids) return;
    const payload = {
        ...ids, opId: opIndex, option: widget.actions?.[opIndex - 1] ?? undefined,
        slot: widget.childIndex >= 0 ? widget.childIndex : undefined,
        itemId: widget.itemId >= 0 ? widget.itemId : undefined,
    };
    const target = resolveTransmitFlagWidget(widgetManager, widget, payload);
    const flags = widgetManager?.getWidgetFlags?.(target) ?? target.flags ?? 0;
    const mask = widgetManager?.getWidgetOpMask?.(target) ?? 0;
    return shouldTransmitAction(flags, opIndex - 1, mask) ? payload : undefined;
}
