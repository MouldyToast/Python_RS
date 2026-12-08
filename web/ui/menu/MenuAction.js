import { sendWalk } from "../../network/serverConnection/outgoing/movement.js";
import { sendLocExamine, sendLocInteract } from "../../network/serverConnection/outgoing/interact.js";
import { MenuOpcode } from "./MenuState.js";

export function menuAction(entry, {client, socket}, ctrl) {
    switch (entry.opcode) {
        case MenuOpcode.WalkHere:
            sendWalk(socket, entry.tile, ctrl);
            break;
        case MenuOpcode.ExamineObject:
            sendLocExamine(socket, entry.targetId);
            break;
        case MenuOpcode.ItemUseOnGameObject:
            client.useSelectedItemOnFromMenu({...entry, ctrl}, socket);
            break;
        case MenuOpcode.Cancel:
            client.clearItemSelection();
            break;
        case MenuOpcode.GameObjectFirstOption:
        case MenuOpcode.GameObjectSecondOption:
        case MenuOpcode.GameObjectThirdOption:
        case MenuOpcode.GameObjectFourthOption:
        case MenuOpcode.GameObjectFifthOption:
            sendLocInteract(socket, entry, ctrl);
    }
}
