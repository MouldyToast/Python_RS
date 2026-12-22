// Cache completion precedes the inventory prediction, as in TSPS widgetReleaseInput.ts.
import { BACKPACK_INVENTORY_ID, INVENTORY_GROUP_ID, EQUIPMENT_SIDE_GROUP_ID } from "../../OsrsClient.js";
import { DRAG_TARGET } from "./widgetDragInput.js";

function resolveInventoryDropTargetSlot(manager, parent, x, y) {
    const children = parent.widget.children ?? [];
    const origin = children[0];
    if (!origin) return;
    // The stock inventory uses a 42x36 pitch, including the gaps between slots.
    const col = Math.floor((x - parent.x - origin.x) / 42);
    const row = Math.floor((y - parent.y - origin.y) / 36);
    if (col < 0 || col >= 4 || row < 0) return;
    const target = children[row * 4 + col];
    return target && (manager.getWidgetFlags(target) & DRAG_TARGET) ? target : undefined;
}

export function completeInventoryDrag(client, drag, position, {x, y}, target, send, hit) {
    const {widget} = drag;
    return client.enqueueWidgetWork(async () => {
        const {widgetManager: manager} = client;
        if (manager.getWidgetByUid(widget.uid) !== widget) return;
        const parent = manager.getWidgetByUid(widget.parentUid);
        if (!parent) return;
        const drop = target && (hit?.parentUid === parent.uid
            ? hit : resolveInventoryDropTargetSlot(manager, target, x, y));
        const from = widget.childIndex, to = drop?.childIndex;
        const items = client.widgetInventories.get(BACKPACK_INVENTORY_ID);
        const sourceItem = items?.[from]?.itemId ?? -1;
        const targetItem = items?.[to]?.itemId ?? -1;
        const current = !manager.isEffectivelyHidden(parent.uid) && sourceItem === drag.itemId &&
            items[from].count === drag.count;
        const moved = current && drop && from !== to;
        const root = manager.root;
        await client.executeScriptListener(widget, widget.onDragComplete, {
            mouseX: position.x - drag.parent.x,
            mouseY: position.y - drag.parent.y,
            dragTarget: moved ? drop : undefined,
        }, undefined, "onDragComplete");
        if (manager.root !== root || !moved) return;
        if (send(from, to, sourceItem, targetItem, parent.uid)) await client.handleInventorySlotMove(from, to);
        else await client.refreshInventoryWidgets();
    });
}

export function completeWidgetDrag(client, drag, position, pointer, parent, send, hit, sendDrag) {
    const {widget, mountId} = drag;
    if (drag.click && (widget.groupId === INVENTORY_GROUP_ID || widget.groupId === EQUIPMENT_SIDE_GROUP_ID)) {
        return completeInventoryDrag(client, drag, position, pointer, parent, send, hit);
    }
    // Bank drag scripts can swap both visual items. Snapshot their identities first.
    const targetItem = hit?.itemId ?? -1;
    return client.enqueueWidgetWork(async () => {
        const manager = client.widgetManager;
        const current = w => manager.getWidgetByUid(w.uid) === w && !manager.isEffectivelyHidden(w.uid);
        if (!current(widget) || widget.itemId !== drag.itemId || widget.itemQuantity !== drag.count ||
            manager.groups?.get(widget.groupId)?.mountId !== mountId) return;
        const target = parent && hit && current(hit) && (hit.itemId ?? -1) === targetItem &&
            (manager.getWidgetFlags(hit) & DRAG_TARGET) ? hit : undefined;
        const root = manager.root;
        await client.executeScriptListener(widget, widget.onDragComplete, {
            mouseX: Math.trunc(position.x - drag.parent.x + (drag.parent.widget.scrollX ?? 0)),
            mouseY: Math.trunc(position.y - drag.parent.y + (drag.parent.widget.scrollY ?? 0)),
            dragTarget: target,
        }, undefined, "onDragComplete");
        if (target && root === manager.root && mountId != null && manager.groups.get(widget.groupId)?.mountId === mountId) {
            sendDrag(widget.id ?? widget.uid, widget.childIndex ?? -1, drag.itemId ?? -1,
                target.id ?? target.uid, target.childIndex ?? -1, targetItem, mountId);
        }
    });
}
