// Drag timing and parent bounds adapted from TSPS widgetDragInput.ts.
export const CLIENT_CYCLE_MS = 20;
export { FLAG_DRAG_ON as DRAG_TARGET } from "../../../widgets/WidgetFlags.js";

export function clampDragTarget(drag, parent) {
    const {x, y, offsetX, offsetY, widget} = drag;
    return {
        x: Math.max(parent.x, Math.min(x - offsetX, parent.x + parent.widget.width - widget.width)),
        y: Math.max(parent.y, Math.min(y - offsetY, parent.y + parent.widget.height - widget.height)),
    };
}
