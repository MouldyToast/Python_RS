import { getWidgetInputHits } from "./widgetInputSetup.js";
// TSPS applies zoom before ordinary widget scrolling over content type 1338.
export function processWidgetMinimapWheelInput(client, overlay, event, x, y) {
    if (!client.minimapZoomEnabled || overlay.menu) return false;
    if (!overlay.minimap.clickGeometry?.contains(x, y) &&
        !getWidgetInputHits(overlay).some(({widget, x0, y0, x1, y1}) => widget.contentType === 1338 &&
            x >= x0 && y >= y0 && x < x1 && y < y1)) return false;
    client.applyMinimapWheelZoom(event.deltaY);
    event.preventDefault();
    event.stopPropagation();
    return true;
}
