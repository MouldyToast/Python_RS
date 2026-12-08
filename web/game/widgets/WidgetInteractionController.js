// Inventory pointer capture and drag lifecycle adapted from TSPS.
import { CLIENT_CYCLE_MS, DRAG_TARGET, clampDragTarget } from "./input/widgetDragInput.js";
import { completeInventoryDrag } from "./input/widgetReleaseInput.js";

const cycle = () => Math.floor(performance.now() / CLIENT_CYCLE_MS);

export class WidgetInteractionController {
    constructor(client, overlay, send) {
        this.client = client;
        this.overlay = overlay;
        this.send = send;
    }

    pickUp(event, widget, x, y, click) {
        const manager = this.client.widgetManager;
        if (this.held || !widget.onDrag || !((manager.getWidgetFlags(widget) >> 17) & 7)) return;
        const rect = this.overlay.hitRects.find(entry => entry.widget === widget);
        const parent = this.overlay.hitRects.find(entry => entry.widget.uid === widget.parentUid);
        if (!rect || !parent) return;
        this.held = {
            widget, parent, click, x, y, pointerId: event.pointerId, cycle: cycle(),
            startX: rect.x, startY: rect.y, offsetX: x - rect.x, offsetY: y - rect.y,
            itemId: widget.itemId, count: widget.itemQuantity,
        };
        this.overlay.canvas.setPointerCapture(event.pointerId);
        this.frame = requestAnimationFrame(this.update);
    }

    move(event, x, y) {
        if (this.held?.pointerId !== event.pointerId) return false;
        Object.assign(this.held, {x, y});
        return true;
    }

    update = () => {
        const held = this.held;
        if (!held) return;
        const manager = this.client.widgetManager;
        if (manager.getWidgetByUid(held.widget.uid) !== held.widget ||
            manager.isEffectivelyHidden(held.widget.uid) || held.widget.itemId !== held.itemId ||
            held.widget.itemQuantity !== held.count) {
            this.release(held.pointerId, held.x, held.y, true);
            return;
        }
        const parent = this.overlay.hitRects.find(entry => entry.widget.uid === held.widget.parentUid) ?? held.parent;
        held.parent = parent;
        const position = clampDragTarget(held, parent);
        const now = cycle();
        const distance = Math.max(Math.abs(position.x - held.startX), Math.abs(position.y - held.startY));
        if (held.dragging || (now - held.cycle + 1 > held.widget.dragThreshold && distance > held.widget.dragZoneSize)) {
            held.dragging = true;
            const previous = this.overlay.drag;
            if (previous?.widget !== held.widget || previous.x !== position.x || previous.y !== position.y) {
                this.overlay.drag = {widget: held.widget, ...position};
                this.overlay.requestRender();
            }
            if (now !== held.lastDragCycle) {
                held.lastDragCycle = now;
                const widget = held.widget;
                void this.client.enqueueWidgetWork(() => this.client.executeScriptListener(widget, widget.onDrag, {
                    mouseX: position.x - parent.x,
                    mouseY: position.y - parent.y,
                }, undefined, "onDrag")).catch(() => {});
            }
        }
        this.frame = requestAnimationFrame(this.update);
    };

    release(pointerId, x, y, cancelled = false) {
        const held = this.held;
        if (!held || held.pointerId !== pointerId) return;
        this.held = undefined;
        cancelAnimationFrame(this.frame);
        this.suppressClick = true;
        if (held.dragging) {
            const parent = cancelled ? undefined : held.parent;
            const position = clampDragTarget({...held, x, y}, held.parent);
            const manager = this.client.widgetManager;
            const hit = parent && this.overlay.hitRects.findLast(({widget, x0, x1, y0, y1}) =>
                widget.parentUid === parent.widget.uid && widget !== held.widget &&
                x >= x0 && x < x1 && y >= y0 && y < y1 && (manager.getWidgetFlags(widget) & DRAG_TARGET));
            const visual = this.overlay.drag;
            void completeInventoryDrag(this.client, held, position, {x, y}, parent, this.send, hit)
                .finally(() => {
                    if (this.overlay.drag !== visual) return;
                    this.overlay.drag = undefined;
                    this.overlay.requestRender();
                }).catch(() => {});
        } else if (!cancelled) {
            held.click();
        }
    }
}
