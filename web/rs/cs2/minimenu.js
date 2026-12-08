// The menu snapshot consumed by the current-client mouseover scripts.
import { MenuTargetType } from "../MenuEntry.js";

export function minMenuSnapshot(client) {
    const component = client.getComponentMenu?.();
    if (component) {
        const {option = "", target = "", numOps = 0} = component;
        return {option, target, numOps, type: option || target ? 7 : 0, hasComponentHover: true};
    }

    const entries = client.menuActiveSimpleEntries.filter(entry => entry.option.toLowerCase() !== "cancel");
    const top = entries[0];
    if (!top && client.widgetPointer) {
        const {selectedItem, selectedSpell} = client.clientState;
        if (selectedItem) return {option: "Use", target: `${selectedItem.name} ->`, numOps: 1, type: 1};
        if (selectedSpell) return {option: selectedSpell.actionName || "Cast",
            target: `${selectedSpell.spellName} ->`, numOps: 1, type: 1};
    }
    const option = top?.option ?? "";
    let type = option.toLowerCase() === "walk here" ? 1 : 0;
    switch (top?.targetType) {
        case MenuTargetType.NPC: type = 2; break;
        case MenuTargetType.LOC: type = 3; break;
        case MenuTargetType.OBJ: type = 4; break;
        case MenuTargetType.PLAYER: type = 6; break;
    }
    return {option, target: top?.target ?? "", numOps: entries.length, type, hasComponentHover: false};
}
