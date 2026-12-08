// Widget operations are picked from the rendered, clipped tree in reverse paint order.
export function findWidgetAtPoint(overlay, event, matches) {
    const bounds = overlay.canvas.getBoundingClientRect();
    const x = event.clientX - bounds.left, y = event.clientY - bounds.top;
    for (let index = overlay.hitRects.length - 1; index >= 0; index--) {
        const {widget, x0, y0, x1, y1} = overlay.hitRects[index];
        if (x < x0 || y < y0 || x >= x1 || y >= y1) continue;
        if (matches(widget)) return widget;
        if (widget.noClickThrough) break;
    }
}

export function processWidgetPressInput(overlay, event, interaction, x, y) {
    const widget = findWidgetAtPoint(overlay, event, node =>
        node.onHold || node.onClick || (node.isDraggable && node.onDrag));
    if (widget) interaction.press(event, widget, x, y);
}

export function processWidgetClickInput(overlay, event, manager, handleAction) {
    if (event.button !== 0) return;
    const widget = findWidgetAtPoint(overlay, event, node =>
        node.actions?.[0] && (node.onOp || ((manager.getWidgetOpMask(node) | (manager.getWidgetFlags(node) >>> 1)) & 1)));
    if (widget) handleAction(widget, 1);
}
