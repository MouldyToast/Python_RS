import { MenuOpcode } from "./MenuState.js";

export function normalizeMenuEntries(entries) {
    const normal = [], lowPriority = [];
    for (const entry of entries) {
        (entry.opcode < 1000 ? normal : lowPriority).push(entry);
    }
    return normal.reverse().concat(lowPriority.reverse());
}

export function chooseDefaultMenuEntry(entries, {hasSelectedItem, hasSelectedSpell}) {
    if (hasSelectedSpell) return undefined;
    if (hasSelectedItem) return entries.find(entry => entry.opcode === MenuOpcode.ItemUseOnGameObject);
    return entries.find(entry => entry.actionIndex >= 0 && entry.actionIndex < 4)
        ?? entries.find(entry => entry.opcode === MenuOpcode.WalkHere)
        ?? entries[0];
}
