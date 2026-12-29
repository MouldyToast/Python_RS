import { InteractType } from "../../InteractType.js";
import { MenuTargetType } from "../../../rs/MenuEntry.js";
import { MenuOpcode } from "../../../ui/menu/MenuState.js";
import { chooseDefaultMenuEntry, normalizeMenuEntries } from "../../../ui/menu/MenuEngine.js";
import { getNpcMenuActions, NPC_MENU_OPCODES } from "../../../game/menu/WorldMenuBuilder.js";
import { buildPlayerActionEntries } from "./playerMenu.js";
import { osrsTargetLabel, worldEntriesToSimple } from "../../../ui/menu/MenuBridge.js";
import { menuAction } from "../../../ui/menu/MenuAction.js";
import { canWalkHere, headingAction, isHeadingTile } from "../../../game/sailing/HelmSteering.js";
import { locKey } from "../locs.js";

const locOpcodes = [MenuOpcode.GameObjectFirstOption, MenuOpcode.GameObjectSecondOption,
    MenuOpcode.GameObjectThirdOption, MenuOpcode.GameObjectFourthOption, MenuOpcode.GameObjectFifthOption];

function addNpcMenuEntries(client, entries, hit) {
    const {npcType, npcServerId, npcEcsId, npcLevel, spawn} = hit;
    const actor = client.npcEcs.actors.get(npcEcsId);
    if (actor?.spawn !== spawn) return;
    if (!npcType.name || npcType.name === "null" || !npcType.isInteractable) return;

    const vars = client.cs2Vm?.varManager;
    const {selectedItem, selectedSpell, hideNpcOps} = client.clientState;
    // Revision 243 option_attackpriority_npc and followerops_deprioritised.
    const attackOption = vars?.getVarp(1306) ?? 0;
    const localCombatLevel = client.localPlayerCombatLevel ?? 3;
    const followerIndex = vars?.getVarp(447);
    if (npcType.isFollower && followerIndex !== npcServerId) return;
    const followerLowPriority = npcType.lowPriorityFollowerOps && vars?.getVarbit(5599) === 1;
    const target = {targetId: npcType.id, targetType: MenuTargetType.NPC, target: npcType.name,
        targetLevel: npcType.combatLevel, npcServerId, npcEcsId, spawn,
        tile: {x: hit.tileX, y: hit.tileY, plane: npcLevel}};
    const examine = {...target, option: "Examine", opcode: MenuOpcode.ExamineNpc};
    if (followerLowPriority) entries.push(examine);
    if (hideNpcOps) {
        if (!selectedSpell && !followerLowPriority) entries.push(examine);
        return;
    }
    if (selectedItem) {
        entries.push({...target, option: "Use", opcode: MenuOpcode.ItemUseOnNpc,
            itemName: selectedItem.name, npcName: npcType.name});
        return;
    }
    if (selectedSpell) return;
    const actions = getNpcMenuActions(npcType, vars);
    const visibleOps = actor.visibleOps ?? 31;
    // TSPS inserts non-Attack options first, then Attack, both from slot five to one.
    for (let index = 4; index >= 0; index--) {
        const option = actions[index];
        if (!(visibleOps & (1 << index)) || !option || option.toLowerCase() === "attack") continue;
        entries.push({...target, option, opcode: NPC_MENU_OPCODES[index], actionIndex: index,
            deprioritized: followerLowPriority});
    }
    if (attackOption !== 3) {
        for (let index = 4; index >= 0; index--) {
            const option = actions[index];
            if (!(visibleOps & (1 << index)) || option?.toLowerCase() !== "attack") continue;
            entries.push({...target, option, opcode: NPC_MENU_OPCODES[index], actionIndex: index,
                deprioritized: followerLowPriority || attackOption === 1 ||
                    (attackOption === 0 && npcType.combatLevel > localCombatLevel)});
        }
    }
    if (!followerLowPriority) entries.push(examine);
}

function addGroundItemMenuEntries(client, entries, hit) {
    const {tileX: x, tileY: y, plane, worldViewId} = hit;
    const {selectedItem, selectedSpell, hideObjOps} = client.clientState;
    const vars = client.cs2Vm?.varManager;
    const canInteract = client.worldRenderer?.getControlledPlayerWorldViewId() === worldViewId;
    for (const stack of client.groundItems.getPileAt(x, y, plane, worldViewId).reverse()) {
        const type = client.groundItems.types.get(stack.itemId);
        if (!type?.name || type.name === "null") continue;
        const target = {targetType: MenuTargetType.OBJ, targetId: stack.itemId, stackId: stack.id,
            target: type.name, tile: {x, y, plane}};
        if (selectedSpell) continue;
        if (canInteract && selectedItem && !hideObjOps) {
            entries.push({...target, option: "Use", opcode: MenuOpcode.ItemUseOnGroundItem, itemName: selectedItem.name});
            continue;
        }
        if (canInteract && !hideObjOps) {
            for (let actionIndex = 4; actionIndex >= 0; actionIndex--) {
                if (!(stack.opFlags & (1 << actionIndex))) continue;
                const option = type.entityOps?.opName(actionIndex, type.groundActions[actionIndex], vars) ||
                    (actionIndex === 2 ? "Take" : "");
                if (option) entries.push({...target, option, actionIndex, opcode: MenuOpcode.GroundItemFirstOption + actionIndex});
            }
        }
        entries.push({...target, option: "Examine", opcode: MenuOpcode.ExamineGroundItem});
    }
}

function addPlayerMenuEntries(client, entries, hit, walk) {
    const {player, playerServerId} = hit;
    if (client.visiblePlayers?.get(playerServerId)?.name !== player.name) return;
    const target = {targetType: MenuTargetType.PLAYER, targetId: playerServerId, playerName: player.name, target: player.name,
        targetLevel: player.combatLevel, tile: {x: hit.tileX, y: hit.tileY, plane: player.level}};
    const {selectedItem, selectedSpell} = client.clientState;
    if (selectedSpell) return;
    if (selectedItem) {
        entries.push({...target, option: "Use", opcode: MenuOpcode.ItemUseOnPlayer, itemName: selectedItem.name});
        return;
    }
    if (walk) walk.target = osrsTargetLabel(target, client.localPlayerCombatLevel);
    entries.push(...buildPlayerActionEntries(client, target));
}

function addWorldEntityMenuEntries(client, entries, id, currentDeck) {
    const worldView = client.worldViewManager?.getWorldView(id);
    const type = client.worldRenderer?.worldEntityOverlays?.get(id)?.type;
    if (!worldView || !type) return;
    let actions = type.actions.flatMap((option, actionIndex) => option ? [{option, actionIndex}] : []);
    if (!actions.length && type.name && type.name !== "null") actions = [{option: "Board", actionIndex: 0}];
    if (id === currentDeck) {
        const board = actions.find(row => /^board$/i.test(row.option));
        actions = board ? [{...board, option: "Disembark"}] : [];
    }
    for (const {option, actionIndex} of actions) {
        entries.push({option, actionIndex, targetId: id, target: type.name || "ship",
            targetType: MenuTargetType.WORLD_ENTITY, opcode: MenuOpcode.Custom, worldView});
    }
}

export function buildWorldMenuEntries(client, hits, tile, showWalkHere = !!tile, aim) {
    const {selectedItem, selectedSpell} = client.clientState;
    const entries = [{option: "Cancel", opcode: MenuOpcode.Cancel, targetType: MenuTargetType.NONE}];

    const currentDeck = client.worldRenderer?.getControlledPlayerWorldViewId();
    if (showWalkHere && !selectedItem && !selectedSpell) {
        if (aim && isHeadingTile(client, tile)) {
            entries.push({option: "Set heading", opcode: MenuOpcode.SetHeading, tile,
                targetType: MenuTargetType.NONE, swapPinned: true, ...aim});
        } else if (canWalkHere(client, tile, currentDeck)) {
            entries.push({option: "Walk here", opcode: MenuOpcode.WalkHere, targetType: MenuTargetType.NONE, tile});
        }
    }
    const walk = entries.find(entry => entry.opcode === MenuOpcode.WalkHere);
    const locIds = new Set();
    const worldEntityIds = new Set();
    const npcIds = new Set();
    const objTiles = new Set();
    const playerIds = new Set();
    const activeCombatTarget = client.getPlayerPosition?.()?.combatTargetPlayerIndex;
    let deferredPlayer;
    const addPlayer = hit => {
        if (playerIds.has(hit.playerServerId)) return;
        playerIds.add(hit.playerServerId);
        if (hit.playerServerId === activeCombatTarget) deferredPlayer = hit;
        else addPlayerMenuEntries(client, entries, hit, walk);
    };
    const addNpc = hit => {
        if (npcIds.has(hit.npcEcsId)) return;
        npcIds.add(hit.npcEcsId);
        addNpcMenuEntries(client, entries, hit);
    };
    // Insert farthest first so the frontmost loc's primary action ends up at the top.
    for (let i = hits.length - 1; i >= 0; i--) {
        const hit = hits[i];
        if (hit.playerServerId !== undefined) {
            if (playerIds.has(hit.playerServerId)) continue;
            const stack = hit.stackedActors ?? [];
            for (const actor of stack) {
                if (actor.npcEcsId !== undefined && actor.drawPriority !== 0) addNpc(actor);
            }
            for (const actor of stack) {
                if (actor.playerServerId !== undefined && actor.playerServerId !== hit.playerServerId) addPlayer(actor);
            }
            addPlayer(hit);
            for (const actor of stack) {
                if (actor.npcEcsId !== undefined && actor.drawPriority === 0) addNpc(actor);
            }
            continue;
        }
        if (hit.interactType === InteractType.OBJ) {
            const key = `${hit.worldViewId ?? -1},${hit.tileX},${hit.tileY},${hit.plane}`;
            if (!objTiles.has(key)) addGroundItemMenuEntries(client, entries, hit);
            objTiles.add(key);
            continue;
        }
        if (hit.interactType === InteractType.NPC) {
            if (npcIds.has(hit.npcEcsId)) continue;
            for (const npc of hit.stackedNpcs ?? []) addNpc(npc);
            if (hit.drawPriority !== 0) addNpc(hit);
            for (const actor of hit.stackedActors ?? []) {
                if (actor.playerServerId !== undefined) addPlayer(actor);
            }
            if (hit.drawPriority === 0) addNpc(hit);
            continue;
        }
        if (hit.interactType !== InteractType.LOC || !hit.name || hit.name === "null") continue;
        if (hit.worldViewId !== undefined && !worldEntityIds.has(hit.worldViewId)) {
            worldEntityIds.add(hit.worldViewId);
            addWorldEntityMenuEntries(client, entries, hit.worldViewId, currentDeck);
        }
        if (hit.worldViewId !== undefined && hit.worldViewId !== currentDeck) continue;
        const key = `${hit.tileX}|${hit.tileY}|${hit.interactId}`;
        const worldKey = `${hit.worldViewId ?? -1}|${key}`;
        if (locIds.has(worldKey)) continue;
        locIds.add(worldKey);
        const target = {targetType: MenuTargetType.LOC, targetId: hit.interactId, target: hit.name,
            worldViewId: hit.worldViewId, tile: {x: hit.tileX, y: hit.tileY, plane: hit.locLevel}};
        if (selectedItem) {
            entries.push({...target, option: "Use", opcode: MenuOpcode.ItemUseOnGameObject,
                itemName: selectedItem.name, locName: hit.name});
            continue;
        }
        if (selectedSpell) continue;
        const flags = hit.worldViewId === undefined ? client.locOpFlags?.get(key) :
            client.worldRenderer.worldEntityLocs.get(hit.worldViewId)?.addedLocs
                .get(locKey(hit.tileX, hit.tileY, hit.locLevel, hit.locTypeRot & 63))?.opFlags;
        for (let actionIndex = 4; actionIndex >= 0; actionIndex--) {
            const option = hit.actions?.[actionIndex];
            if (!option || (flags !== undefined && !(flags & (1 << actionIndex)))) continue;
            entries.push({...target, option, opcode: locOpcodes[actionIndex], actionIndex});
        }
        entries.push({...target, option: "Examine", opcode: MenuOpcode.ExamineObject});
    }
    if (deferredPlayer) addPlayerMenuEntries(client, entries, deferredPlayer, walk);
    return normalizeMenuEntries(entries);
}

// Hover and click use the same ray at the hull's height, including root water.
function pickHeading(host, client, tile, ray) {
    if (!isHeadingTile(client, tile)) return;
    const point = host.pickSeaPointAt?.(host.getControlledPlayerWorldViewId(), ray);
    return headingAction(client, point);
}

export async function checkInteractions(host) {
    const input = host.inputManager;
    const click = input?.consumeInteraction();
    if (!click) return checkHover(host, input);

    const raycaster = host.sceneRaycaster;
    const maps = host.mapManager?.renderMeshes;
    const area = raycaster.mapAreaProvider?.();
    const {client, socket} = click;
    const isCurrent = () => input.interaction === click && host.sceneRaycaster === raycaster &&
        host.mapManager?.renderMeshes === maps && raycaster.mapAreaProvider?.() === area &&
        socket.readyState === WebSocket.OPEN && client.clientState.selectedItem === click.selectedItem &&
        client.clientState.selectedSpell === click.selectedSpell;
    if (!isCurrent()) return;
    const ray = host.screenToRay(click.clientX, click.clientY);
    if (!ray) return;
    const tile = host.computeTileAt?.(ray);
    const aim = pickHeading(host, client, tile, ray);
    host.pendingInteractionClick = click;
    let hits;
    try {
        hits = await raycaster.raycast(ray, {maxHits: 1000, basePlane: host.getPlayerRawPlane(), focalPx: ray.focalPx});
        if (!isCurrent() || host.pendingInteractionClick !== click) return;
    } finally {
        if (host.pendingInteractionClick === click) host.pendingInteractionClick = undefined;
    }

    const entries = buildWorldMenuEntries(client, hits, tile, !!tile, aim);
    if (click.picked || (client.settings?.leftClickOpensMenu && entries.length > 2)) {
        const rows = worldEntriesToSimple(entries, client.localPlayerCombatLevel).map(entry => ({
            ...entry,
            onClick: event => {
                if (isCurrent()) menuAction(entry, click, event.ctrlKey);
            },
        }));
        const context = {surface: "world", shiftKey: click.shiftKey, ctrlKey: click.ctrlKey};
        host.openWorldMenu(client.clientPlugins?.transformMenuEntries(rows, context) ?? rows, click);
        return;
    }
    const entry = chooseDefaultMenuEntry(entries, {
        hasSelectedItem: !!click.selectedItem, hasSelectedSpell: !!click.selectedSpell,
    });
    if (entry) menuAction(entry, click, click.ctrlKey);
    else if (click.selectedItem) client.clearItemSelection();
}


const lastPassInputs = new WeakMap();

async function checkHover(host, input) {
    const client = host.osrsClient;
    if (!client) return;
    const pointer = input?.getWorldPointer?.();
    const menuOpen = !!client.getOpenMenu?.();
    if (!pointer || menuOpen) {
        lastPassInputs.delete(host);
        client.setWorldMenuEntries([]);
        return;
    }
    const raycaster = host.sceneRaycaster;
    if (!raycaster || host.pendingHover || host.pendingInteractionClick) return;
    const ray = host.screenToRay(pointer.clientX, pointer.clientY);
    if (!ray) {
        client.setWorldMenuEntries([]);
        return;
    }

    // TSPS skips repeated work for an unchanged pointer, camera and client cycle.
    const cycle = Math.floor(performance.now() / 20);
    const maps = host.mapManager?.renderMeshes;
    const plane = host.getPlayerRawPlane();
    const {selectedItem, selectedSpell} = client.clientState;
    const projection = [...ray.eye, ...ray.direction, ray.focalPx, ray.near, ray.far];
    const area = raycaster.mapAreaProvider?.();
    const last = lastPassInputs.get(host);
    if (last?.pointer === pointer && last.cycle === cycle && last.maps === maps && last.area === area &&
        last.plane === plane && last.selectedItem === selectedItem && last.selectedSpell === selectedSpell &&
        projection.every((value, axis) => value === last.projection[axis])) return;
    const pass = {pointer, cycle, maps, area, plane, selectedItem, selectedSpell, projection};
    lastPassInputs.set(host, pass);
    host.pendingHover = pass;
    try {
        const hits = await raycaster.raycast(ray, {maxHits: 1000, basePlane: plane, focalPx: ray.focalPx, waitForLocMeshes: false});
        if (host.pendingHover !== pass || lastPassInputs.get(host) !== pass ||
            host.sceneRaycaster !== raycaster || host.mapManager?.renderMeshes !== maps ||
            raycaster.mapAreaProvider?.() !== area || host.getPlayerRawPlane() !== plane || input.getWorldPointer() !== pointer ||
            client.getOpenMenu?.() || client.clientState.selectedItem !== selectedItem ||
            client.clientState.selectedSpell !== selectedSpell) return;
        // The display-only Walk here row counts even when the ray has no destination tile.
        const tile = host.computeTileAt?.(ray);
        const entries = buildWorldMenuEntries(client, hits, tile, true, pickHeading(host, client, tile, ray));
        client.setWorldMenuEntries(worldEntriesToSimple(entries, client.localPlayerCombatLevel));
    } finally {
        if (host.pendingHover === pass) host.pendingHover = undefined;
    }
}
