import { MenuOpcode } from "../../ui/menu/MenuState.js";

export const NPC_MENU_OPCODES = [MenuOpcode.NpcFirstOption, MenuOpcode.NpcSecondOption,
    MenuOpcode.NpcThirdOption, MenuOpcode.NpcFourthOption, MenuOpcode.NpcFifthOption];

export function getNpcMenuActions(npcType, vars) {
    const actions = [...npcType.actions];
    const {entityOps} = npcType;
    if (entityOps && !entityOps.isEmpty && vars) {
        for (let i = 0; i < actions.length; i++) actions[i] = entityOps.opName(i, actions[i], vars);
    }
    return actions;
}
