// Route pointer and shortcut operations into the same TSPS-style action path.
import { findWidgetAtPoint, processWidgetClickInput } from "./input/widgetClickInput.js";
import { processWidgetShortcutInput } from "./input/widgetShortcutInput.js";
import { WidgetActionRouter } from "./WidgetActionRouter.js";
import { WidgetInteractionController } from "./WidgetInteractionController.js";
import { sendInventoryMove } from "../../network/serverConnection/outgoing/widgets.js";
import { INVENTORY_GROUP_ID } from "../OsrsClient.js";
import { getInventoryOperations } from "./input/widgetPrimaryAction.js";
import { openWidgetMenu, widgetMenuRow } from "../../widgets/gl/choose-option.js";

export class WidgetInputController {
    constructor(client, overlay, getSocket) {
        const router = new WidgetActionRouter(client, getSocket);
        const interaction = new WidgetInteractionController(client, overlay,
            (...args) => sendInventoryMove(getSocket(), ...args));
        const manager = () => client.widgetManager;
        const handleAction = (...args) => {
            void router.handleWidgetAction(...args).catch(error => console.warn("Widget action failed", error));
        };
        const point = event => {
            const bounds = overlay.canvas.getBoundingClientRect();
            return [event.clientX - bounds.left, event.clientY - bounds.top];
        };
        const inventoryItem = event => findWidgetAtPoint(overlay, event, widget =>
            widget.groupId === INVENTORY_GROUP_ID && widget.itemId >= 0 && !widget.hidden);
        const setMenu = menu => {
            overlay.menu = menu;
            overlay.requestRender();
        };
        const openMenu = (widget, entries, x, y) => {
            if (!entries.length) return;
            const menu = openWidgetMenu(overlay.canvas, widget, entries, overlay.textures.getFont(496), x, y);
            setMenu({...menu, itemId: widget.itemId});
        };
        const useItem = (item, entries, x, y) => {
            const primary = entries.find(entry => !entry.lowPriority);
            if (primary) handleAction(item, primary.op);
            else openMenu(item, entries, x, y);
        };
        overlay.canvas.addEventListener("pointerdown", event => {
            interaction.suppressClick = false;
            if (event.button !== 0 || overlay.menu) return;
            const item = inventoryItem(event);
            if (!item) return;
            const entries = getInventoryOperations(manager(), item);
            const [x, y] = point(event);
            const itemId = item.itemId;
            interaction.pickUp(event, item, x, y, () => {
                if (manager().getWidgetByUid(item.uid) === item && item.itemId === itemId &&
                    !manager().isEffectivelyHidden(item.uid)) useItem(item, entries, x, y);
            });
        });
        overlay.canvas.addEventListener("pointerup", event => interaction.release(event.pointerId, ...point(event)));
        for (const type of ["pointercancel", "lostpointercapture"]) {
            overlay.canvas.addEventListener(type, event => interaction.release(event.pointerId, ...point(event), true));
        }
        overlay.canvas.addEventListener("click", event => {
            if (interaction.suppressClick) {
                interaction.suppressClick = false;
                return;
            }
            if (overlay.menu) {
                const menu = overlay.menu;
                const choice = menu.entries[widgetMenuRow(menu, ...point(event))];
                setMenu(undefined);
                if (choice && menu.widget.itemId === menu.itemId) handleAction(menu.widget, choice.op);
                return;
            }
            const item = inventoryItem(event);
            if (item) {
                useItem(item, getInventoryOperations(manager(), item), ...point(event));
                return;
            }
            processWidgetClickInput(overlay, event, manager(), handleAction);
        });
        overlay.canvas.addEventListener("contextmenu", event => {
            const item = inventoryItem(event);
            if (!item) return;
            event.preventDefault();
            openMenu(item, getInventoryOperations(manager(), item), ...point(event));
        });
        overlay.canvas.parentElement.addEventListener("pointerdown", event => {
            if (overlay.menu && event.target !== overlay.canvas) setMenu(undefined);
        }, true);
        overlay.canvas.addEventListener("keydown", event => {
            if (event.key === "Escape" && overlay.menu) {
                event.stopPropagation();
                setMenu(undefined);
                return;
            }
            processWidgetShortcutInput(manager(), event, handleAction);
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
            client.widgetPointer = {x, y};
            if (interaction.move(event, x, y)) return;
            if (overlay.menu) {
                overlay.menu.hovered = widgetMenuRow(overlay.menu, x, y);
                overlay.requestRender();
                return;
            }
            onHover(findWidgetAtPoint(overlay, event,
                widget => widget.onMouseOver || widget.onMouseRepeat || widget.onMouseLeave));
        });
        overlay.canvas.addEventListener("pointerleave", () => {
            client.widgetPointer = undefined;
            onHover(undefined);
        });
    }
}
