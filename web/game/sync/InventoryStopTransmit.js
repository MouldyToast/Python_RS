import { markInvTransmit } from "../TransmitCycles.js";

// Keep the container and its capacity available to existing widget and CS2 readers.
export function stopInventoryTransmit(inventories, inventoryId, cycles) {
    const slots = inventories.get(inventoryId);
    if (slots) {
        for (let slot = 0; slot < slots.length; slot++) {
            slots[slot] = {slot, itemId: -1, count: 0};
        }
    }
    markInvTransmit(cycles, inventoryId & 0x7fff);
}
