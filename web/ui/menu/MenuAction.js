import { sendWalk } from "../../network/serverConnection/outgoing/movement.js";
import { sendLocExamine, sendLocInteract, sendNpcExamine, sendNpcOption } from "../../network/serverConnection/outgoing/interact.js";
import { MenuTargetType } from "../../rs/MenuEntry.js";
import { MenuOpcode } from "./MenuState.js";

export function menuAction(entry, {client, socket}, ctrl) {
    if (entry.targetType === MenuTargetType.NPC &&
        client.npcEcs.actors.get(entry.npcEcsId)?.spawn !== entry.spawn) return;
    switch (entry.opcode) {
        case MenuOpcode.WalkHere:
            sendWalk(socket, entry.tile, ctrl);
            break;
        case MenuOpcode.ExamineObject:
            sendLocExamine(socket, entry.targetId);
            break;
        case MenuOpcode.ExamineNpc:
            sendNpcExamine(socket, entry.npcServerId);
            break;
        case MenuOpcode.ItemUseOnNpc:
        case MenuOpcode.ItemUseOnGameObject:
            client.useSelectedItemOnFromMenu({...entry, ctrl}, socket);
            break;
        case MenuOpcode.Cancel:
            client.clearItemSelection();
            break;
        case MenuOpcode.NpcFirstOption:
        case MenuOpcode.NpcSecondOption:
        case MenuOpcode.NpcThirdOption:
        case MenuOpcode.NpcFourthOption:
        case MenuOpcode.NpcFifthOption:
            sendNpcOption(socket, entry.npcServerId, entry.actionIndex + 1, ctrl);
            break;
        case MenuOpcode.GameObjectFirstOption:
        case MenuOpcode.GameObjectSecondOption:
        case MenuOpcode.GameObjectThirdOption:
        case MenuOpcode.GameObjectFourthOption:
        case MenuOpcode.GameObjectFifthOption:
            sendLocInteract(socket, entry, ctrl);
    }
}
