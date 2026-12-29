import { sendWalk } from "../../network/serverConnection/outgoing/movement.js";
import { sendLocExamine, sendLocInteract, sendNpcExamine, sendNpcOption, sendGroundItemOption, sendGroundItemExamine, sendPlayerOption, sendWorldEntityOption } from "../../network/serverConnection/outgoing/interact.js";
import { MenuTargetType } from "../../rs/MenuEntry.js";
import { MenuOpcode } from "./MenuState.js";
import { canWalkHere, isHeadingTile, sendHelmHeading } from "../../game/sailing/HelmSteering.js";

export function menuAction(entry, {client, socket}, ctrl) {
    if (entry.targetType === MenuTargetType.WORLD_ENTITY) {
        if (client.worldViewManager.getWorldView(entry.targetId) === entry.worldView) {
            sendWorldEntityOption(socket, entry.targetId, entry.actionIndex + 1);
        }
        return;
    }
    if (entry.targetType === MenuTargetType.LOC && entry.worldViewId !== undefined &&
        client.worldRenderer?.getControlledPlayerWorldViewId() !== entry.worldViewId) return;
    if (entry.targetType === MenuTargetType.NPC &&
        client.npcEcs.actors.get(entry.npcEcsId)?.spawn !== entry.spawn) return;
    if (entry.targetType === MenuTargetType.PLAYER) {
        if (client.visiblePlayers.get(entry.targetId)?.name !== entry.playerName) return;
        if (entry.opcode >= MenuOpcode.PlayerFirstOption && entry.opcode <= MenuOpcode.PlayerEighthOption) {
            sendPlayerOption(socket, entry.targetId, entry.actionIndex + 1, ctrl);
            return;
        }
    }
    if (entry.targetType === MenuTargetType.OBJ) {
        const stack = client.groundItems.getStackById(entry.stackId);
        if (!stack || stack.itemId !== entry.targetId) return;
        if (entry.opcode === MenuOpcode.ExamineGroundItem) {
            sendGroundItemExamine(socket, stack.id);
            return;
        }
        if (entry.actionIndex !== undefined && stack.opFlags & (1 << entry.actionIndex)) {
            sendGroundItemOption(socket, stack.id, entry.actionIndex + 1, ctrl);
            return;
        }
    }
    switch (entry.opcode) {
        case MenuOpcode.SetHeading:
            if (isHeadingTile(client, entry.tile)) sendHelmHeading(client, socket, entry.heading, entry.entity);
            return;
        case MenuOpcode.WalkHere:
            if (!entry.tile || !canWalkHere(client, entry.tile, client.worldRenderer?.getControlledPlayerWorldViewId())) return;
            sendWalk(socket, entry.tile, ctrl, entry.minimap);
            client.clientState.destination = entry.tile;
            client.onMinimapRender?.();
            break;
        case MenuOpcode.ExamineObject:
            sendLocExamine(socket, entry.targetId);
            break;
        case MenuOpcode.ExamineNpc:
            sendNpcExamine(socket, entry.npcServerId);
            break;
        case MenuOpcode.ItemUseOnPlayer:
        case MenuOpcode.ItemUseOnGroundItem:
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
