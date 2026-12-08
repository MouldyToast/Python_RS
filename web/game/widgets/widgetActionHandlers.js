import { BACKPACK_INVENTORY_ID, INVENTORY_GROUP_ID } from "../OsrsClient.js";
import { getWidgetTargetLabel } from "../../widgets/menu/utils.js";
import { sendInventoryUseOn } from "../../network/serverConnection/outgoing/inventoryChat.js";

export function handleWidgetActionTargeting(client, widget, op, getSocket) {
    if (widget.groupId !== INVENTORY_GROUP_ID || widget.childIndex < 0) return false;
    const {widgetManager: manager, clientState} = client;
    const slot = widget.childIndex;
    const items = client.widgetInventories.get(BACKPACK_INVENTORY_ID);
    const itemId = items?.[slot]?.itemId ?? -1;
    const selected = clientState.selectedItem;
    if (selected) {
        if (Date.now() - selected.enteredAt < 50) return true;
        if (itemId >= 0 && itemId === widget.itemId && (slot !== selected.slot || itemId !== selected.itemId) &&
            items?.[selected.slot]?.itemId === selected.itemId) {
            sendInventoryUseOn(getSocket(), {
                slot: selected.slot, itemId: selected.itemId,
                target: {kind: "inv", slot, itemId},
            });
        }
        client.clearItemSelection();
        return true;
    }
    if (op !== 0) return false;
    if (itemId >= 0 && itemId === widget.itemId && widget.targetVerb?.toLowerCase() === "use" &&
        ((manager.getWidgetFlags(widget) >>> 11) & 0x3f)) {
        clientState.selectedItem = {
            widget: widget.parentUid,
            slot,
            itemId,
            name: getWidgetTargetLabel(widget),
            enteredAt: Date.now(),
        };
        manager.invalidateWidgetRender();
        client.onWidgetRender?.();
    }
    return true;
}
