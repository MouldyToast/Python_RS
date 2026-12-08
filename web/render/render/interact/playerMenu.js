import { MenuTargetType } from "../../../rs/MenuEntry.js";
import { MenuOpcode } from "../../../ui/menu/MenuState.js";

// Insert from back to front. Feed the revision's actual SET_PLAYER_OP slots
// into the TSPS menu so the dispatched slot and the label stay together.
const PLAYER_ACTION_INSERT_ORDER = [7, 6, 5, 4, 3, 1, 2, 0];

export function buildPlayerActionEntries(client, target) {
    const entries = [];
    const vars = client.cs2Vm?.varManager;
    for (const actionIndex of PLAYER_ACTION_INSERT_ORDER) {
        const option = client.clientState.playerOptions.get(actionIndex + 1);
        if (!option?.option) continue;
        if (option.option === "Trade with" && vars?.getVarbit(6580) === 1) continue;
        let deprioritized = !option.priority;
        if (option.option === "Attack") {
            const attack = vars?.getVarp(1107) ?? 0;
            if (attack === 3) continue;
            deprioritized ||= attack === 1 || (attack === 0 && target.targetLevel > client.localPlayerCombatLevel);
        }
        entries.push({...target, targetType: MenuTargetType.PLAYER, option: option.option,
            actionIndex, opcode: MenuOpcode.PlayerFirstOption + actionIndex, deprioritized});
    }
    return entries;
}
