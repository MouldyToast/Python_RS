import { getWidgetInputHits } from "./widgetInputSetup.js";
import { widgetPoint } from "../../../ui/UiScale.js";
import { deriveMenuEntriesForWidget } from "../../../widgets/menu/utils.js";
import { getPrimaryWidgetAction } from "./widgetPrimaryAction.js";

// Widget operations are picked from the rendered, clipped tree in reverse paint order.
export function findWidgetAtPoint(overlay, event, matches) {
    const [x, y] = widgetPoint(overlay.canvas, event, overlay.cssScale);
    const hits = getWidgetInputHits(overlay);
    for (let index = hits.length - 1; index >= 0; index--) {
        const {widget, x0, y0, x1, y1} = hits[index];
        if (x < x0 || y < y0 || x >= x1 || y >= y1) continue;
        if (matches(widget)) return widget;
        if (widget.noClickThrough) break;
    }
}

export function processWidgetPressInput(overlay, event, interaction, x, y) {
    const widget = findWidgetAtPoint(overlay, event, node =>
        node.onHold || node.onClickRepeat || node.onClick || (node.isDraggable && node.onDrag));
    if (widget) interaction.press(event, widget, x, y);
}

export function processWidgetClickInput(overlay, event, manager, handleAction) {
    if (event.button !== 0) return;
    let primary;
    const widget = findWidgetAtPoint(overlay, event, node => {
        primary = getPrimaryWidgetAction(deriveMenuEntriesForWidget(manager, node));
        return !!primary;
    });
    if (widget) handleAction(widget, primary.op);
}
