// Held widget listeners run per 20 ms client cycle, as in TSPS.
const MAX_CYCLES_DUE = 10;

export function processWidgetHoldInput(client, hitRects, held, now) {
    const {widget, x, y} = held;
    const cycles = Math.min(now - held.lastHoldCycle, MAX_CYCLES_DUE);
    held.lastHoldCycle = now;
    if (cycles <= 0) return;
    const rect = hitRects.find(entry => entry.widget === widget);
    if (!rect || x < rect.x0 || x >= rect.x1 || y < rect.y0 || y >= rect.y1) return;
    const context = {mouseX: Math.trunc(x - rect.x), mouseY: Math.trunc(y - rect.y)};
    void client.enqueueWidgetWork(async () => {
        for (let i = 0; i < cycles; i++) {
            const type = widget.onHold ? "onHold" : "onClickRepeat";
            if (!await client.executeScriptListener(widget, widget[type], context, undefined, type)) break;
        }
    }).catch(() => {});
}
