// Reverse hit order and wheel listener context follow TSPS widgetScrollWheelInput.ts.
function isVisibleSurface(widget) {
    if (widget.noClickThrough) return true;
    const visible = (widget.transparency ?? widget.opacity ?? 0) < 255;
    switch (widget.type) {
        case 0: return visible && widget.filled;
        case 3: return visible;
        case 5: return visible && (widget.spriteId >= 0 || widget.itemId >= 0);
        case 6: return widget.modelId >= 0 || widget.itemId >= 0;
        default: return false;
    }
}

export function getWidgetScrollWheelInput(client, hitRects, x, y) {
    const manager = client.widgetManager;
    const listeners = [];
    let blocked = false;
    for (let i = hitRects.length - 1; i >= 0; i--) {
        const {widget, x0, y0, x1, y1, x: widgetX} = hitRects[i];
        if (x < x0 || x >= x1 || y < y0 || y >= y1 ||
            manager.getWidgetByUid(widget.uid) !== widget || manager.isEffectivelyHidden(widget.uid)) continue;
        // Cache script 39 owns world zoom and checks the user's zoom varbits.
        const viewport = widget.onScroll?.[0] === 39;
        if (viewport && (blocked || listeners.length)) break;
        if (widget.onScroll?.length) listeners.push({widget, mouseX: Math.trunc(x - widgetX)});
        if (viewport) break;
        if (isVisibleSurface(widget)) blocked = true;
        if (widget.noScrollThrough && widget.isIf3 !== false) {
            blocked = true;
            break;
        }
    }
    return {listeners, blocked: blocked || listeners.length > 0};
}

export async function processWidgetScrollWheelInput(client, listeners, wheelNotches) {
    if (!wheelNotches) return;
    for (const {widget, mouseX} of listeners) {
        const manager = client.widgetManager;
        if (manager.getWidgetByUid(widget.uid) !== widget || manager.isEffectivelyHidden(widget.uid)) continue;
        await client.executeScriptListener(widget, widget.onScroll, {mouseX, mouseY: wheelNotches}, undefined, "onScroll");
    }
}
