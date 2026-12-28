import { shouldTransmitAction } from "../../widgets/WidgetFlags.js";
import { isPauseButtonWidget } from "../../widgets/menu/utils.js";
import { handleWidgetActionTargeting } from "./widgetActionHandlers.js";
import { sendWidgetAction } from "../../network/serverConnection/outgoing/widgets.js";
import { WELCOME_SCREEN_GROUP_ID } from "../OsrsClient.js";

function interfaceParent(manager, groupId) {
    for (const parent of manager.interfaceParents?.values() ?? []) {
        if (parent.group === groupId) return parent;
    }
}

export class WidgetActionRouter {
    constructor(client, getSocket) {
        this.client = client;
        this.getSocket = getSocket;
    }

    async handleWidgetAction(widget, op, opSubIndex = 0, targetName = "") {
        const manager = this.client.widgetManager;
        const root = manager.root;
        if (!root || root === this.pendingRoot || manager.isEffectivelyHidden(widget.uid)) return;
        if (manager.getWidgetByUid(widget.uid) !== widget) return;
        const uid = widget.id ?? widget.uid;
        const slot = widget.childIndex ?? -1;
        const component = manager.getWidgetByUid(uid);
        const mountId = manager.groups?.get(widget.groupId)?.mountId;
        const parent = interfaceParent(manager, widget.groupId);
        const mounted = () => this.client.widgetManager === manager && manager.root === root &&
            component && manager.getWidgetByUid(uid) === component &&
            manager.groups?.get(widget.groupId)?.mountId === mountId && interfaceParent(manager, widget.groupId) === parent;
        if (isPauseButtonWidget(manager, widget)) {
            if (component && manager.meslayerContinueWidget !== component && this.client.sendResumePauseButton(uid, slot)) {
                manager.meslayerContinueWidget = component;
            }
            return;
        }
        if (handleWidgetActionTargeting(this.client, widget, op, this.getSocket)) return;
        const itemId = widget.itemId ?? -1;
        // Worn controls own the operation, while a child holds the displayed item.
        const displayItem = slot === -1 && mountId != null && itemId < 0
            ? widget.children?.find(child => child?.itemId >= 0) : undefined;
        if (opSubIndex && !widget.submenuActions?.[op - 1]?.[opSubIndex - 1]) return;
        const dismissesRoot = root.groupId === WELCOME_SCREEN_GROUP_ID;
        if (dismissesRoot) this.pendingRoot = root;
        let sent = false;
        const pauseSequence = this.client.resumePauseButtonSequence;
        let ran;
        try {
            if (widget.onOp) {
                const listener = widget.onOp, action = widget.actions?.[op - 1], count = widget.itemQuantity;
                ran = await this.client.enqueueWidgetWork(() => {
                    if (!mounted()) return false;
                    // Pending transmits can rebuild the row between the click and this queue turn.
                    // Resolve the live child only if the original operation is still identical.
                    const live = slot < 0 ? component : component.children?.[slot] ?? manager.getWidgetByUid(widget.uid);
                    if (!live || manager.isEffectivelyHidden(live.uid) || (live.itemId ?? -1) !== itemId ||
                        live.itemQuantity !== count || live.actions?.[op - 1] !== action ||
                        live.onOp?.length !== listener.length || !listener.every((arg, i) => arg === live.onOp[i])) return false;
                    if (live !== widget && (!parent || opSubIndex || live.id !== uid || live.childIndex !== slot)) return false;
                    return this.client.executeScriptListener(live, live.onOp, {opIndex: op, opSubIndex, targetName}, undefined, "onOp");
                });
                if (ran === false) return;
            }
            // Cache scripts such as sailing_menu_frame_click rebuild their own children.
            // The clicked child still identifies the server slot while its component is mounted.
            if (this.client.resumePauseButtonSequence !== pauseSequence || !mounted()) return;
            const current = slot < 0 ? component : component.children?.[slot] ?? manager.getWidgetByUid(widget.uid);
            // A confirmation can remove its own children before transmission. Keep the
            // original slot only after its listener ran on this mount. A replacement must match.
            const consumed = ran === true && mountId != null && !current;
            if (itemId >= 0 && !consumed &&
                (current?.itemId !== itemId || (current !== widget && mountId == null))) return;
            const mask = manager.getWidgetOpMask(widget);
            if (shouldTransmitAction(manager.getWidgetFlags(widget), op - 1, mask)) {
                sent = sendWidgetAction(this.getSocket(), uid, op, slot, displayItem?.itemId ?? itemId, opSubIndex, mountId);
            }
        } finally {
            if (!sent && this.pendingRoot === root) this.pendingRoot = undefined;
        }
    }
}
