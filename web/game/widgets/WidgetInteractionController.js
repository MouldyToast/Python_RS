import { getWidgetInputHits } from "./input/widgetInputSetup.js";
// Widget pointer capture and drag lifecycle adapted from TSPS.
import { CLIENT_CYCLE_MS, DRAG_TARGET, clampDragTarget } from "./input/widgetDragInput.js";
import { resolveClickedWidgetParent } from "./interaction/widgetDragHelpers.js";
import { completeWidgetDrag } from "./input/widgetReleaseInput.js";

import { processWidgetHoldInput } from "./input/widgetHoldInput.js";

const cycle = () => Math.floor(performance.now() / CLIENT_CYCLE_MS);

export class WidgetInteractionController {
    constructor(client, overlay, send, sendDrag) {
        this.client = client;
        this.overlay = overlay;
        this.send = send;
        this.sendDrag = sendDrag;
    }

    pickUp(event, widget, x, y, click, offset) {
        const manager = this.client.widgetManager;
        if (this.held || !(widget.onDrag || widget.onDragComplete) || !(widget.isDraggable || ((manager.getWidgetFlags(widget) >> 17) & 7))) return;
        const hits = getWidgetInputHits(this.overlay);
        const rect = hits.find(entry => entry.widget === widget);
        const parentWidget = resolveClickedWidgetParent(manager, widget);
        const parent = hits.find(entry => entry.widget === parentWidget);
        if (!rect || !parent) return;
        this.held = {
            mountId: manager.groups?.get(widget.groupId)?.mountId,
            widget, parent, click, x, y, pointerId: event.pointerId, cycle: cycle(),
            startX: rect.x, startY: rect.y, offsetX: offset?.x ?? x - rect.x, offsetY: offset?.y ?? y - rect.y,
            itemId: widget.itemId, count: widget.itemQuantity, dragging: !!offset,
        };
        if (!this.pendingPress?.release) this.overlay.canvas.setPointerCapture(event.pointerId);
        this.frame = requestAnimationFrame(this.update);
    }

    press(event, widget, x, y) {
        if (this.held || this.pendingPress) return;
        if (widget.onHold || widget.onClickRepeat) {
            this.held = {widget, x, y, pointerId: event.pointerId, lastHoldCycle: cycle() - 1};
            this.overlay.canvas.setPointerCapture(event.pointerId);
            this.update();
            return;
        }
        if (widget.isDraggable && widget.onDrag) {
            this.pickUp(event, widget, x, y);
            return;
        }
        if (!widget.onClick) return;
        const {client, overlay} = this;
        const rect = getWidgetInputHits(overlay).find(entry => entry.widget === widget);
        const press = this.pendingPress = {event, x, y};
        overlay.canvas.setPointerCapture(event.pointerId);
        void client.enqueueWidgetWork(async () => {
            if (this.pendingPress !== press || press.release?.cancelled) return;
            await client.executeScriptListener(widget, widget.onClick, {
                mouseX: Math.trunc(x - rect.x), mouseY: Math.trunc(y - rect.y),
            }, undefined, "onClick");
        }).finally(() => {
            if (this.pendingPress === press) this.pendingPress = undefined;
        }).catch(() => {});
    }

    setDragSource(widget, xOffset, yOffset) {
        const press = this.pendingPress;
        if (!press || press.release?.cancelled) return;
        this.pickUp(press.event, widget, press.x, press.y, undefined, {x: xOffset, y: yOffset});
        if (press.release) {
            const {x, y} = press.release;
            this.release(press.event.pointerId, x, y);
        }
    }

    move(event, x, y) {
        if (this.held?.pointerId === event.pointerId) {
            Object.assign(this.held, {x, y});
            return true;
        }
        if (this.pendingPress?.event.pointerId !== event.pointerId) return false;
        Object.assign(this.pendingPress, {x, y});
        return true;
    }

    update = () => {
        const held = this.held;
        if (!held) return;
        const manager = this.client.widgetManager;
        if (manager.getWidgetByUid(held.widget.uid) !== held.widget ||
            manager.isEffectivelyHidden(held.widget.uid) ||
            (held.parent && (held.widget.itemId !== held.itemId || held.widget.itemQuantity !== held.count))) {
            this.release(held.pointerId, held.x, held.y, true);
            return;
        }
        if (!held.parent) {
            processWidgetHoldInput(this.client, getWidgetInputHits(this.overlay), held, cycle());
            this.frame = requestAnimationFrame(this.update);
            return;
        }
        const parent = getWidgetInputHits(this.overlay).find(entry => entry.widget === held.parent.widget) ?? held.parent;
        held.parent = parent;
        const position = clampDragTarget(held, parent);
        const now = cycle();
        const distance = Math.max(Math.abs(position.x - held.startX), Math.abs(position.y - held.startY));
        if (held.dragging || (now - held.cycle + 1 > (held.widget.dragThreshold ?? 0) &&
            distance > (held.widget.dragZoneSize ?? 0))) {
            held.dragging = true;
            const previous = this.overlay.drag;
            if (previous?.widget !== held.widget || previous.x !== position.x || previous.y !== position.y) {
                this.overlay.drag = {widget: held.widget, ...position};
                this.overlay.requestRender();
            }
            if (held.widget.onDrag && now !== held.lastDragCycle) {
                held.lastDragCycle = now;
                const widget = held.widget;
                void this.client.enqueueWidgetWork(() => this.client.executeScriptListener(widget, widget.onDrag, {
                    mouseX: Math.trunc(position.x - parent.x + (parent.widget.scrollX ?? 0)),
                    mouseY: Math.trunc(position.y - parent.y + (parent.widget.scrollY ?? 0)),
                }, undefined, "onDrag")).catch(() => {});
            }
        }
        this.frame = requestAnimationFrame(this.update);
    };

    release(pointerId, x, y, cancelled = false) {
        const held = this.held;
        if (!held || held.pointerId !== pointerId) {
            const press = this.pendingPress;
            if (press?.event.pointerId === pointerId && !press.release) {
                press.release = {x, y, cancelled};
            }
            return;
        }
        this.held = undefined;
        cancelAnimationFrame(this.frame);
        this.suppressClick = true;
        if (held.dragging) {
            const parent = cancelled ? undefined : held.parent;
            const position = clampDragTarget({...held, x, y}, held.parent);
            const manager = this.client.widgetManager;
            const hit = parent && getWidgetInputHits(this.overlay).findLast(({widget, x0, x1, y0, y1}) =>
                widget !== held.widget &&
                x >= x0 && x < x1 && y >= y0 && y < y1 && (manager.getWidgetFlags(widget) & DRAG_TARGET));
            const visual = this.overlay.drag;
            void completeWidgetDrag(this.client, held, position, {x, y}, parent, this.send, hit?.widget, this.sendDrag)
                .finally(() => {
                    if (this.overlay.drag !== visual) return;
                    this.overlay.drag = undefined;
                    this.overlay.requestRender();
                }).catch(error => console.warn("Widget drag failed", error));
        } else if (!cancelled) {
            held.click?.();
        }
    }
}
