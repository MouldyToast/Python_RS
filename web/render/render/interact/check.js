import { InteractType } from "../../InteractType.js";
import { MenuTargetType } from "../../../rs/MenuEntry.js";
import { MenuOpcode } from "../../../ui/menu/MenuState.js";
import { chooseDefaultMenuEntry, normalizeMenuEntries } from "../../../ui/menu/MenuEngine.js";
import { menuAction } from "../../../ui/menu/MenuAction.js";

const locOpcodes = [MenuOpcode.GameObjectFirstOption, MenuOpcode.GameObjectSecondOption,
    MenuOpcode.GameObjectThirdOption, MenuOpcode.GameObjectFourthOption, MenuOpcode.GameObjectFifthOption];

export function buildWorldMenuEntries(client, hits, tile) {
    const {selectedItem, selectedSpell} = client.clientState;
    const entries = [{option: "Cancel", opcode: MenuOpcode.Cancel, targetType: MenuTargetType.NONE}];
    if (tile && !selectedItem && !selectedSpell) {
        entries.push({option: "Walk here", opcode: MenuOpcode.WalkHere, targetType: MenuTargetType.NONE, tile});
    }
    const locIds = new Set();
    // Insert farthest first so the frontmost loc's primary action ends up at the top.
    for (let i = hits.length - 1; i >= 0; i--) {
        const hit = hits[i];
        if (hit.interactType !== InteractType.LOC || !hit.name || hit.name === "null") continue;
        const key = `${hit.tileX}|${hit.tileY}|${hit.interactId}`;
        if (locIds.has(key)) continue;
        locIds.add(key);
        const target = {targetType: MenuTargetType.LOC, targetId: hit.interactId, target: hit.name,
            tile: {x: hit.tileX, y: hit.tileY, plane: hit.locLevel}};
        if (selectedItem) {
            entries.push({...target, option: "Use", opcode: MenuOpcode.ItemUseOnGameObject,
                target: `${selectedItem.name} -> ${hit.name}`});
            continue;
        }
        if (selectedSpell) continue;
        const flags = client.locOpFlags?.get(key);
        for (let actionIndex = 4; actionIndex >= 0; actionIndex--) {
            const option = hit.actions?.[actionIndex];
            if (!option || (flags !== undefined && !(flags & (1 << actionIndex)))) continue;
            entries.push({...target, option, opcode: locOpcodes[actionIndex], actionIndex});
        }
        entries.push({...target, option: "Examine", opcode: MenuOpcode.ExamineObject});
    }
    return normalizeMenuEntries(entries);
}

export async function checkInteractions(host) {
    const input = host.inputManager;
    const click = input?.consumeInteraction();
    if (!click) return;

    const raycaster = host.sceneRaycaster;
    const maps = host.mapManager?.renderMeshes;
    const revision = host.locRevision;
    const {client, socket} = click;
    const isCurrent = () => input.interaction === click && host.sceneRaycaster === raycaster &&
        host.mapManager?.renderMeshes === maps && host.locRevision === revision &&
        socket.readyState === WebSocket.OPEN && client.clientState.selectedItem === click.selectedItem &&
        client.clientState.selectedSpell === click.selectedSpell;
    if (!isCurrent()) return;
    const ray = host.screenToRay(click.clientX, click.clientY);
    if (!ray) return;
    const tile = host.computeTileAt?.(ray);
    host.pendingInteractionClick = click;
    let hits;
    try {
        hits = await raycaster.raycast(ray, {maxHits: 1000, basePlane: host.getPlayerRawPlane(), focalPx: ray.focalPx});
        if (!isCurrent() || host.pendingInteractionClick !== click) return;
    } finally {
        if (host.pendingInteractionClick === click) host.pendingInteractionClick = undefined;
    }

    const entries = buildWorldMenuEntries(client, hits, tile);
    if (click.picked || (client.settings?.leftClickOpensMenu && entries.length > 2)) {
        host.openWorldMenu(entries.map(entry => ({...entry, onClick: event => {
            if (isCurrent()) menuAction(entry, click, event.ctrlKey);
        }})), click);
        return;
    }
    const entry = chooseDefaultMenuEntry(entries, {
        hasSelectedItem: !!click.selectedItem, hasSelectedSpell: !!click.selectedSpell,
    });
    if (entry) menuAction(entry, click, click.ctrlKey);
    else if (click.selectedItem) client.clearItemSelection();
}
