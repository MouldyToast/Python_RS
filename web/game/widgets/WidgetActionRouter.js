// Dispatch onOp before the server operation, as in TSPS.
import { handleWidgetActionTargeting } from "./widgetActionHandlers.js";
import { sendWidgetAction } from "../../network/serverConnection/outgoing/widgets.js";
import { INVENTORY_GROUP_ID, WELCOME_SCREEN_GROUP_ID } from "../OsrsClient.js";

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
        if (handleWidgetActionTargeting(this.client, widget, op, this.getSocket)) return;
        const itemId = widget.groupId === INVENTORY_GROUP_ID ? widget.itemId : -1;
        if (opSubIndex && !widget.submenuActions?.[op - 1]?.[opSubIndex - 1]) return;
        const dismissesRoot = root.groupId === WELCOME_SCREEN_GROUP_ID;
        if (dismissesRoot) this.pendingRoot = root;
        let sent = false;
        try {
            if (widget.onOp) {
                await this.client.enqueueWidgetWork(() =>
                    this.client.executeScriptListener(widget, widget.onOp, {opIndex: op, opSubIndex, targetName}, undefined, "onOp"));
            }
            if (manager.root !== root || manager.getWidgetByUid(widget.uid) !== widget ||
                (itemId >= 0 && widget.itemId !== itemId)) return;
            const mask = manager.getWidgetOpMask(widget);
            const legacy = (manager.getWidgetFlags(widget) >>> 1) & 0x3ff;
            if ((mask || legacy) & (1 << (op - 1))) {
                sent = sendWidgetAction(this.getSocket(), widget.id ?? widget.uid, op, widget.childIndex ?? -1, itemId, opSubIndex);
            }
        } finally {
            if (!sent && this.pendingRoot === root) this.pendingRoot = undefined;
        }
    }
}
