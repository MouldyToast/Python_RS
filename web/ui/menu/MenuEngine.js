import { MenuOpcode } from "./MenuState.js";

export function normalizeMenuEntries(entries) {
    const normal = [], lowPriority = [];
    for (const entry of entries) {
        (entry.opcode < 1000 && !entry.deprioritized ? normal : lowPriority).push(entry);
    }
    normal.reverse();
    const pinned = normal.findIndex(entry => entry.swapPinned);
    if (pinned > 0) normal.unshift(...normal.splice(pinned, 1));
    return normal.concat(lowPriority.reverse());
}

export function chooseDefaultMenuEntry(entries, {hasSelectedItem, hasSelectedSpell}) {
    if (hasSelectedSpell) return undefined;
    if (hasSelectedItem) return entries.find(entry =>
        entry.opcode === MenuOpcode.ItemUseOnGameObject || entry.opcode === MenuOpcode.ItemUseOnNpc ||
        entry.opcode === MenuOpcode.ItemUseOnGroundItem || entry.opcode === MenuOpcode.ItemUseOnPlayer);
    return entries.find(entry => entry.swapPinned)
        ?? entries.find(entry => !entry.deprioritized && entry.opcode < 1000 && entry.actionIndex >= 0)
        ?? entries.find(entry => entry.opcode === MenuOpcode.WalkHere)
        ?? entries[0];
}
