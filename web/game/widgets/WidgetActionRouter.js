import { isPauseButtonWidget } from "../../widgets/menu/utils.js";
import { handleWidgetActionTargeting } from "./widgetActionHandlers.js";
import { sendWidgetAction } from "../../network/serverConnection/outgoing/widgets.js";
import { WELCOME_SCREEN_GROUP_ID } from "../OsrsClient.js";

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
        if (isPauseButtonWidget(manager, widget)) {
            if (component && manager.meslayerContinueWidget !== component && this.client.sendResumePauseButton(uid, slot)) {
                manager.meslayerContinueWidget = component;
            }
            return;
        }
        if (handleWidgetActionTargeting(this.client, widget, op, this.getSocket)) return;
        const itemId = widget.itemId ?? -1;
        if (opSubIndex && !widget.submenuActions?.[op - 1]?.[opSubIndex - 1]) return;
        const dismissesRoot = root.groupId === WELCOME_SCREEN_GROUP_ID;
        if (dismissesRoot) this.pendingRoot = root;
        let sent = false;
        const pauseSequence = this.client.resumePauseButtonSequence;
        try {
            if (widget.onOp) {
                await this.client.enqueueWidgetWork(() =>
                    this.client.executeScriptListener(widget, widget.onOp, {opIndex: op, opSubIndex, targetName}, undefined, "onOp"));
            }
            // Cache scripts such as sailing_menu_frame_click rebuild their own children.
            // The clicked child still identifies the server slot while its component is mounted.
            if (this.client.resumePauseButtonSequence !== pauseSequence ||
                manager.root !== root || !component || manager.getWidgetByUid(uid) !== component ||
                (itemId >= 0 && (manager.getWidgetByUid(widget.uid) !== widget || widget.itemId !== itemId))) return;
            const mask = manager.getWidgetOpMask(widget);
            const legacy = (manager.getWidgetFlags(widget) >>> 1) & 0x3ff;
            if ((mask || legacy) & (1 << (op - 1))) {
                sent = sendWidgetAction(this.getSocket(), uid, op, slot, itemId, opSubIndex);
            }
        } finally {
            if (!sent && this.pendingRoot === root) this.pendingRoot = undefined;
        }
    }
}
