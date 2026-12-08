import { MenuTargetType } from "../../rs/MenuEntry.js";
import { MenuOpcode } from "./MenuState.js";

// Forward a submenu row with its original one-based index, as in TSPS MenuBridge.
export function widgetEntriesToSimple(entries) {
    return entries.map(entry => {
        if (!entry.subOptions) return entry;
        const subEntries = entry.subOptions.flatMap((option, index) =>
            option ? [{option, target: "", op: entry.op, opSubIndex: index + 1}] : []);
        return {...entry, subEntries};
    });
}

export function combatLevelColorTag(targetLevel, localPlayerLevel) {
    const diff = localPlayerLevel - targetLevel;
    if (diff < -9) return "<col=ff0000>";
    if (diff < -6) return "<col=ff3000>";
    if (diff < -3) return "<col=ff7000>";
    if (diff < 0) return "<col=ffb000>";
    if (diff > 9) return "<col=00ff00>";
    if (diff > 6) return "<col=40ff00>";
    if (diff > 3) return "<col=80ff00>";
    return diff > 0 ? "<col=c0ff00>" : "<col=ffff00>";
}

export function osrsTargetLabel(entry, localPlayerCombatLevel) {
    if (entry.targetType === MenuTargetType.OBJ) {
        const target = `<col=ff9040>${entry.target}</col>`;
        return entry.itemName ? `<col=ff9040>${entry.itemName}</col><col=ffffff> -> </col>${target}` : target;
    }
    if (entry.targetType === MenuTargetType.PLAYER) {
        const level = entry.targetLevel;
        const suffix = level > 0 ? `${combatLevelColorTag(level, localPlayerCombatLevel)}  (level-${level})</col>` : "";
        const target = `<col=ffffff>${entry.target}</col>${suffix}`;
        return entry.itemName ? `<col=ff9040>${entry.itemName}</col><col=ffffff> -> </col>${target}` : target;
    }
    if (entry.targetType === MenuTargetType.LOC) {
        if (entry.opcode === MenuOpcode.ItemUseOnGameObject) {
            return `<col=ff9040>${entry.itemName}</col><col=ffffff> -> </col><col=00ffff>${entry.locName}</col>`;
        }
        return `<col=00ffff>${entry.target}</col>`;
    }
    if (entry.targetType !== MenuTargetType.NPC) return entry.target;
    const level = entry.targetLevel;
    const suffix = level > 0
        ? `${combatLevelColorTag(level, localPlayerCombatLevel)}  (level-${level})</col>` : "";
    if (entry.opcode === MenuOpcode.ItemUseOnNpc) {
        const {itemName, npcName} = entry;
        return `<col=ff9040>${itemName}</col><col=ffffff> -> </col><col=ffff00>${npcName}</col>${suffix}`;
    }
    return `<col=ffff00>${entry.target}</col>${suffix}`;
}


export function worldEntriesToSimple(entries, localPlayerCombatLevel) {
    return entries.map(entry => ({...entry, target: osrsTargetLabel(entry, localPlayerCombatLevel)}));
}
