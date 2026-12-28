import { getWidgetInputHits } from "./input/widgetInputSetup.js";
import { WORLD_MAP_GROUP_ID } from "../worldMap/WorldMapController.js";
import { finishWorldMapClick, handleWorldMapDragInput } from "../worldMap/WorldMapInput.js";
import { INTERACTION_WORLD_ROOT, TileInteractionMode } from "../InteractionModes.js";
import { sendHelmHeading } from "../sailing/HelmSteering.js";
import { menuAction } from "../../ui/menu/MenuAction.js";
import { MenuOpcode } from "../../ui/menu/MenuState.js";
import { processWidgetMinimapWheelInput } from "./input/widgetMinimapWheelInput.js";
import { CHATBOX_INPUT_UID } from "../../widgets/gl/chatbox.js";
import { getWidgetScrollWheelInput, processWidgetScrollWheelInput } from "./input/widgetScrollWheelInput.js";
// Route pointer and shortcut operations into the same TSPS-style action path.
import { findWidgetAtPoint, processWidgetClickInput, processWidgetPressInput } from "./input/widgetClickInput.js";
import { processWidgetShortcutInput } from "./input/widgetShortcutInput.js";
import { WidgetActionRouter } from "./WidgetActionRouter.js";
import { WidgetInteractionController } from "./WidgetInteractionController.js";
import { sendWidgetDrag } from "../../network/serverConnection/outgoing/bank.js";
import { getDragDepth } from "../../widgets/WidgetFlags.js";
import { sendInventoryMove } from "../../network/serverConnection/outgoing/widgets.js";
import { EQUIPMENT_SIDE_GROUP_ID, INVENTORY_GROUP_ID } from "../OsrsClient.js";
import { getPrimaryWidgetAction } from "./input/widgetPrimaryAction.js";
import { deriveMenuEntriesForWidget, getWidgetTargetLabel } from "../../widgets/menu/utils.js";
import { openWidgetMenu, scrollWidgetMenu, updateWidgetMenuHover, widgetMenuEntryAt } from "../../widgets/gl/choose-option.js";
import { widgetEntriesToSimple } from "../../ui/menu/MenuBridge.js";

const ALL_SETTINGS_GROUP = 134;
const RESTORE_CHAT_KEYBOARD_SCRIPT = 2158;
const CHATBOX_ROOT_UID = 162 << 16;

export class WidgetInputController {
    onInterfaceClosed(groupId) {
        if (groupId !== ALL_SETTINGS_GROUP) return;
        const chat = this.client.widgetManager.getWidgetByUid(CHATBOX_ROOT_UID);
        if (chat) return this.client.runWidgetListener(chat, [RESTORE_CHAT_KEYBOARD_SCRIPT]);
    }

    constructor(client, overlay, getSocket, input) {
        this.client = client;
        const router = new WidgetActionRouter(client, getSocket);
        const interaction = new WidgetInteractionController(client, overlay,
            (...args) => sendInventoryMove(getSocket(), ...args),
            (...args) => sendWidgetDrag(getSocket(), ...args));
        client.widgetInteraction = interaction;
        const manager = () => client.widgetManager;
        const handleAction = (...args) => {
            void router.handleWidgetAction(...args).catch(error => console.warn("Widget action failed", error));
        };
        const point = event => overlay.point(event);
        const worldMapHit = event => {
            const control = findWidgetAtPoint(overlay, event, node =>
                node.groupId === WORLD_MAP_GROUP_ID && (node.onClick || node.onClickRepeat || node.onOp));
            if (overlay.menu || control) return;
            const widget = findWidgetAtPoint(overlay, event, node => node.contentType === 1400);
            if (widget) return getWidgetInputHits(overlay).find(hit => hit.widget === widget);
        };
        const inventoryItem = event => findWidgetAtPoint(overlay, event, widget =>
            widget.childIndex >= 0 && !widget.hidden && (
                ((widget.groupId === INVENTORY_GROUP_ID || widget.groupId === EQUIPMENT_SIDE_GROUP_ID) && widget.itemId >= 0)
                || (getDragDepth(manager().getWidgetFlags(widget)) && widget.actions?.some(Boolean))));
        const contextWidget = event => inventoryItem(event) ?? findWidgetAtPoint(overlay, event,
            node => deriveMenuEntriesForWidget(manager(), node).length > 0);
        const inventoryEntries = widget => {
            const {selectedItem, selectedSpell, shiftClickDrop} = client.clientState;
            const shiftClickObjType = !selectedItem && !selectedSpell && shiftClickDrop && input.isShiftDown() &&
                widget.groupId === INVENTORY_GROUP_ID && widget.itemId >= 0
                ? client.cs2Types?.objTypeLoader.load(widget.itemId) : undefined;
            return deriveMenuEntriesForWidget(manager(), widget, selectedItem, shiftClickObjType);
        };
        client.getComponentMenu = () => {
            const pointer = input.pointer;
            if (!client.widgetPointer || !pointer || pointer.world) return;
            let entries = [];
            const widget = findWidgetAtPoint(overlay, pointer, node => {
                entries = inventoryEntries(node);
                return entries.length > 0;
            });
            if (!widget) return {};
            const primary = getPrimaryWidgetAction(entries) ?? entries[0];
            const name = getWidgetTargetLabel(widget);
            return {option: primary.option, target: primary.target ?? (name ? `<col=ff9040>${name}</col>` : ""),
                numOps: entries.length};
        };
        const font = () => overlay.textures.getFont(496);
        let submenuTimer;
        const setMenu = menu => {
            clearTimeout(submenuTimer);
            overlay.menu = menu;
            overlay.requestRender();
        };
        const openMenu = (widget, entries, x, y) => {
            const rows = widgetEntriesToSimple(entries);
            const transformed = client.clientPlugins?.transformMenuEntries(rows, {surface: "widget", widget}) ?? rows;
            if (!transformed.length) return;
            const menu = openWidgetMenu(overlay.layoutViewport, widget, transformed, font(), x, y);
            setMenu({...menu, itemId: widget.itemId, count: widget.itemQuantity,
                mountId: manager().groups?.get(widget.groupId)?.mountId, selection: client.clientState.selectedItem});
        };
        const hoverMenu = (x, y) => {
            const menu = overlay.menu;
            if (!menu) return;
            clearTimeout(submenuTimer);
            const now = performance.now();
            if (!updateWidgetMenuHover(overlay.layoutViewport, menu, font(), x, y, now)) setMenu(undefined);
            else if (menu.pendingRow !== undefined) {
                submenuTimer = setTimeout(() => {
                    if (overlay.menu === menu) hoverMenu(x, y);
                }, Math.max(0, menu.openAt - now));
            }
            overlay.requestRender();
        };
        const useItem = (item, entries, x, y) => {
            const primary = getPrimaryWidgetAction(entries);
            if (primary) handleAction(item, primary.op);
            else openMenu(item, entries, x, y);
        };
        overlay.canvas.addEventListener("pointerdown", event => {
            interaction.suppressClick = false;
            const map = !overlay.menu && overlay.minimap?.clickGeometry;
            const press = map && manager().isMinimapClickable() && point(event);
            if (event.button === 2 && press && map.contains(...press)) {
                client.setMinimapZoom(4);
                return;
            }
            if (event.button !== 0) return;
            if (overlay.menu) {
                const menu = overlay.menu;
                const choice = widgetMenuEntryAt(menu, ...point(event));
                overlay.canvas.setPointerCapture(event.pointerId);
                interaction.suppressClick = true;
                if (!menu.widget) {
                    setMenu(undefined);
                    choice?.onClick?.(event);
                    return;
                }
                if (choice?.onClick) choice.onClick(event);
                else if (choice?.op !== undefined && menu.widget.itemId === menu.itemId &&
                    menu.widget.itemQuantity === menu.count && manager().groups?.get(menu.widget.groupId)?.mountId === menu.mountId &&
                    menu.selection === client.clientState.selectedItem) {
                    handleAction(menu.widget, choice.op, choice.opSubIndex, choice.target ?? menu.target);
                } else client.clearItemSelection();
                setMenu(undefined);
                return;
            }
            if (worldMapHit(event) && client.worldMap?.worldMapState.isLoaded()) {
                client.worldMap.pointerId = event.pointerId;
                client.worldMap.worldMapPressTime = event.timeStamp;
                handleWorldMapDragInput(client.worldMap, ...point(event), true, true);
                overlay.canvas.setPointerCapture(event.pointerId);
                overlay.canvas.focus({preventScroll: true});
                interaction.suppressClick = true;
                return;
            }
            const hasWidgetAction = findWidgetAtPoint(overlay, event, node =>
                node.actions?.some(Boolean) || node.onClick || node.onMouseRepeat);
            if (!hasWidgetAction && press && map.contains(...press)) {
                const socket = getSocket();
                if (socket?.readyState !== WebSocket.OPEN) return;
                interaction.suppressClick = true;
                const [x, y] = press;
                if (client.interactionModes?.tileMode(INTERACTION_WORLD_ROOT) === TileInteractionMode.Heading) {
                    sendHelmHeading(client, socket, map.headingAt(x, y));
                } else {
                    const tile = map.tileAt(x, y);
                    if (tile.x >= 0 && tile.x < 16384 && tile.y >= 0 && tile.y < 16384) {
                        const minimap = map.telemetry(x, y, event.shiftKey);
                        menuAction({opcode: MenuOpcode.WalkHere, tile, minimap}, {client, socket}, event.ctrlKey);
                    }
                }
                return;
            }
            if (findWidgetAtPoint(overlay, event, node => node.uid === CHATBOX_INPUT_UID)) {
                overlay.canvas.focus({preventScroll: true});
            }
            const item = inventoryItem(event);
            const [x, y] = point(event);
            if (!item) {
                processWidgetPressInput(overlay, event, interaction, x, y);
                return;
            }
            const entries = inventoryEntries(item);
            const itemId = item.itemId;
            const count = item.itemQuantity;
            const mountId = manager().groups.get(item.groupId)?.mountId;
            const selection = client.clientState.selectedItem;
            interaction.pickUp(event, item, x, y, () => {
                if (manager().groups.get(item.groupId)?.mountId === mountId && item.itemQuantity === count &&
                    manager().getWidgetByUid(item.uid) === item && item.itemId === itemId &&
                    selection === client.clientState.selectedItem && !manager().isEffectivelyHidden(item.uid)) useItem(item, entries, x, y);
            });
        });
        const endMapDrag = (event, cancelled = false) => {
            if (event.pointerId !== client.worldMap?.pointerId) return;
            const [x, y] = point(event);
            finishWorldMapClick(client.worldMap, cancelled ? undefined : worldMapHit(event),
                x, y, event.timeStamp, getSocket());
            handleWorldMapDragInput(client.worldMap, x, y, false, false);
            client.worldMap.pointerId = undefined;
        };
        overlay.canvas.addEventListener("pointerup", event => {
            endMapDrag(event);
            interaction.release(event.pointerId, ...point(event));
        });
        for (const type of ["pointercancel", "lostpointercapture"]) {
            overlay.canvas.addEventListener(type, event => {
                endMapDrag(event, true);
                interaction.release(event.pointerId, ...point(event), true);
            });
        }
        overlay.canvas.addEventListener("click", event => {
            if (interaction.suppressClick) {
                interaction.suppressClick = false;
                return;
            }
            const item = inventoryItem(event);
            if (item) {
                useItem(item, inventoryEntries(item), ...point(event));
                return;
            }
            if (client.clientState.selectedItem) {
                client.clearItemSelection();
                return;
            }
            processWidgetClickInput(overlay, event, manager(), handleAction);
        });
        overlay.canvas.addEventListener("contextmenu", event => {
            if (overlay.menu && !overlay.menu.widget) return;
            const widget = contextWidget(event);
            if (!widget) return;
            openMenu(widget, inventoryEntries(widget), ...point(event));
        });
        const host = overlay.canvas.parentElement;
        host.addEventListener("pointermove", event => {
            if (overlay.menu) hoverMenu(...point(event));
        });
        host.addEventListener("pointerleave", () => {
            if (overlay.menu) setMenu(undefined);
        });
        let wheelFrame;
        let wheelNotches = 0;
        let wheelListeners;
        let wheelSession;
        host.addEventListener("wheel", event => {
            if (overlay.canvas.hidden || !event.deltaY) return;
            const [x, y] = point(event);
            const notches = input.wheelNotchCounter.addEvent(event, performance.now());
            if (overlay.menu && scrollWidgetMenu(overlay.menu, x, y, notches)) {
                event.preventDefault();
                event.stopPropagation();
                overlay.requestRender();
                return;
            }
            if (processWidgetMinimapWheelInput(client, overlay, event, x, y, notches)) return;
            const {blocked, listeners} = getWidgetScrollWheelInput(client, getWidgetInputHits(overlay), x, y);
            if (!blocked) return;
            event.preventDefault();
            event.stopPropagation();
            if (wheelSession !== client.cs2Session) wheelNotches = 0;
            wheelSession = client.cs2Session;
            wheelNotches += notches;
            wheelListeners = listeners;
            if (wheelFrame !== undefined) return;
            wheelFrame = requestAnimationFrame(() => {
                const steps = wheelNotches, current = wheelListeners;
                wheelNotches = 0;
                wheelFrame = undefined;
                if (wheelSession === client.cs2Session) {
                    void client.enqueueWidgetWork(() => processWidgetScrollWheelInput(client, current, steps)).catch(() => {});
                }
            });
        }, {capture: true, passive: false});
        host.addEventListener("pointerdown", event => {
            if (client.worldMap && (event.button !== 0 || event.target !== overlay.canvas || !worldMapHit(event))) {
                client.worldMap.lastWorldMapClick = undefined;
            }
            if (event.target === overlay.canvas) return;
            if (overlay.menu?.widget) setMenu(undefined);
            // A world click consumes the selection after the scene resolves its target.
        }, true);
        host.addEventListener("keydown", event => {
            if (event.key === "Escape" && overlay.menu) {
                event.stopPropagation();
                setMenu(undefined);
                client.clearItemSelection();
                return;
            }
            processWidgetShortcutInput(manager(), event, handleAction, client.cs2Vm);
        });

        const onHover = widget => {
            const previous = this.hovered;
            if (previous === widget) return;
            this.hovered = widget;
            void client.enqueueWidgetWork(async () => {
                if (previous?.onMouseLeave) await client.executeScriptListener(previous, previous.onMouseLeave, undefined, undefined, "onMouseLeave");
                if (this.hovered !== widget || !widget) return;
                const event = widget.onMouseOver ? "onMouseOver" : "onMouseRepeat";
                if (widget[event]) await client.executeScriptListener(widget, widget[event], undefined, undefined, event);
            }).catch(() => {});
        };
        overlay.canvas.addEventListener("pointermove", event => {
            const [x, y] = point(event);
            if (!input.pointer) client.widgetPointer = {x, y};
            if (event.pointerId === client.worldMap?.pointerId) {
                handleWorldMapDragInput(client.worldMap, x, y, false, true);
                return;
            }
            if (interaction.move(event, x, y)) return;
            if (overlay.menu) return;
            onHover(findWidgetAtPoint(overlay, event,
                widget => widget.onMouseOver || widget.onMouseRepeat || widget.onMouseLeave));
        });
        overlay.canvas.addEventListener("pointerleave", () => {
            if (!input.pointer) client.widgetPointer = undefined;
            onHover(undefined);
        });
    }
}
