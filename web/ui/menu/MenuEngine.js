import { MenuOpcode } from "./MenuState.js";

export function normalizeMenuEntries(entries) {
    const normal = [], lowPriority = [];
    for (const entry of entries) {
        (entry.opcode < 1000 && !entry.deprioritized ? normal : lowPriority).push(entry);
    }
    return normal.reverse().concat(lowPriority.reverse());
}

export function chooseDefaultMenuEntry(entries, {hasSelectedItem, hasSelectedSpell}) {
    if (hasSelectedSpell) return undefined;
    if (hasSelectedItem) return entries.find(entry =>
        entry.opcode === MenuOpcode.ItemUseOnGameObject || entry.opcode === MenuOpcode.ItemUseOnNpc ||
        entry.opcode === MenuOpcode.ItemUseOnGroundItem || entry.opcode === MenuOpcode.ItemUseOnPlayer);
    return entries.find(entry => !entry.deprioritized && entry.opcode < 1000 && entry.actionIndex >= 0)
        ?? entries.find(entry => entry.opcode === MenuOpcode.WalkHere)
        ?? entries[0];
}
