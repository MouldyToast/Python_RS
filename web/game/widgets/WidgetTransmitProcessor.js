// Timer, chat and var-transmit paths adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
export const FADE_OVERLAY_GROUP = 174;
const MOUSE_FOLLOWING_TIMERS = new Set([4725]);

// Each listener consumes its own position in the last 32 changes, including
// repeated writes to one id. A hidden component keeps its previous position.
class TransmitBuffer {
    ids = new Int32Array(32);
    count = 0;

    add(id) {
        this.ids[this.count++ & 31] = id;
    }

    consume(widget, cursor, triggers) {
        const last = widget[cursor] ?? 0;
        if (last === this.count) return false;
        widget[cursor] = this.count;
        if (!triggers?.length || this.count - last > 32) return true;
        for (let i = last; i < this.count; i++) {
            if (triggers.includes(this.ids[i & 31])) return true;
        }
        return false;
    }
}

export class WidgetTransmitProcessor {
    constructor(widgetManager, executeScriptListener, isSceneHeld) {
        this.isSceneHeld = isSceneHeld;
        this.widgetManager = widgetManager;
        this.executeScriptListener = executeScriptListener;
        this.clear();
    }

    clear() {
        this.fadeDelayed = false;
        this.heldFadeClose = undefined;
        this.chatCycle = this.miscCycle = 0;
        this.mouseFollowingInput = undefined;
        this.changedVarps = new TransmitBuffer();
        this.changedInventories = new TransmitBuffer();
        this.changedStats = new TransmitBuffer();
        for (const group of this.widgetManager.loadedGroups?.values() ?? []) {
            for (const widget of group.widgets.values()) {
                widget.lastChangedVarpCount = widget.lastChangedInvCount = widget.lastChangedStatCount = 0;
                widget.lastChatCycle = widget.lastMiscCycle = 0;
            }
        }
    }

    markChatTransmit() {
        this.chatCycle++;
    }

    markMiscTransmit() {
        this.miscCycle++;
    }

    recordVarpChange(id) {
        this.changedVarps.add(id);
    }

    *walkWidgets(roots, visibleOnly) {
        const stack = [...roots];
        while (stack.length) {
            const widget = stack.pop();
            if (!widget || (visibleOnly && (widget.hidden || widget.isHidden))) continue;
            yield widget;
            const children = this.widgetManager.getStaticChildrenByParentUid(widget.uid);
            for (let i = children.length - 1; i >= 0; i--) stack.push(children[i]);
            for (let i = (widget.children?.length ?? 0) - 1; i >= 0; i--) stack.push(widget.children[i]);
        }
    }

    async triggerInitialVarTransmitForGroup(groupId) {
        const manager = this.widgetManager;
        const group = manager.groups.get(groupId);
        if (!group) return;
        const count = this.changedVarps.count;
        for (const widget of this.walkWidgets(manager.getAllGroupRoots(groupId), false)) {
            if (manager.groups.get(groupId) !== group) return;
            if (!widget.varTransmitTriggers?.length || manager.getWidgetByUid(widget.uid) !== widget) continue;
            if (widget.onVarTransmit?.[0] > 0) {
                await this.executeScriptListener(widget, widget.onVarTransmit, undefined, undefined, "onVarTransmit");
            }
            widget.lastChangedVarpCount = count;
        }
    }

    async processWidgetTransmits() {
        const manager = this.widgetManager;
        const root = manager.root;
        if (!root?.initialized) return;
        const request = manager.rootRequest;
        const roots = [...manager.getAllGroupRoots(manager.rootInterface)];
        for (const [uid, parent] of manager.interfaceParents) {
            if (!manager.isEffectivelyHidden(uid)) roots.push(...manager.getAllGroupRoots(parent.group));
        }
        const events = [], refresh = new Set(), inventories = [], queuedInv = new Set();
        const queue = (widget, type) => events.push({widget, type, args: widget[type]});
        const visited = new Set();
        for (const widget of this.walkWidgets(roots, true)) {
            if (visited.has(widget)) continue;
            visited.add(widget);
            if (widget.onChatTransmit && this.chatCycle > (widget.lastChatCycle ?? 0)) {
                queue(widget, "onChatTransmit");
                widget.lastChatCycle = this.chatCycle;
            }
            if (widget.onStatTransmit && this.changedStats.consume(widget, "lastChangedStatCount", widget.statTransmitTriggers)) {
                queue(widget, "onStatTransmit");
            }
            if (widget.onVarTransmit && this.changedVarps.consume(widget, "lastChangedVarpCount", widget.varTransmitTriggers)) {
                queue(widget, "onVarTransmit");
                refresh.add(widget.groupId);
            }
            if (widget.onInvTransmit) {
                inventories.push(widget);
                if (this.changedInventories.consume(widget, "lastChangedInvCount", widget.invTransmitTriggers)) {
                    queue(widget, "onInvTransmit");
                    queuedInv.add(widget);
                }
            }
            if (widget.onMiscTransmit && this.miscCycle > (widget.lastMiscCycle ?? 0)) {
                queue(widget, "onMiscTransmit");
                widget.lastMiscCycle = this.miscCycle;
            }
        }
        for (const widget of inventories) {
            if (refresh.has(widget.groupId) && !queuedInv.has(widget)) queue(widget, "onInvTransmit");
        }
        for (const {widget, type, args} of events) {
            if (request !== manager.rootRequest) return;
            if (widget[type] !== args || !manager.groups.has(widget.groupId) || manager.getWidgetByUid(widget.uid) !== widget) continue;
            await this.executeScriptListener(widget, args, undefined, undefined, type);
        }
    }

    updateMouseFollowingInput(pointer, menuSignature, menu, shiftDown) {
        const last = this.mouseFollowingInput;
        const root = this.widgetManager.root;
        if (last?.pointer === pointer && last?.menuSignature === menuSignature &&
            last?.menu === menu && last?.root === root && last?.shiftDown === shiftDown) return false;
        this.mouseFollowingInput = {pointer, menuSignature, menu, root, shiftDown};
        return true;
    }

    async runMouseFollowingTimers(widget) {
        const args = widget.onTimer;
        if (MOUSE_FOLLOWING_TIMERS.has(args?.[0]) && !this.widgetManager.isEffectivelyHidden(widget.uid)) {
            await this.executeScriptListener(widget, args, undefined, undefined, "onTimer");
        }
    }

    onServerOpen(targetUid, groupId) {
        if (groupId === FADE_OVERLAY_GROUP) this.fadeDelayed = false;
        if (this.heldFadeClose?.targetUid === targetUid) this.heldFadeClose = undefined;
    }

    holdServerClose(targetUid, close) {
        if (this.widgetManager.interfaceParents?.get(targetUid)?.group !== FADE_OVERLAY_GROUP ||
            !this.isFadeWaiting()) return false;
        this.heldFadeClose = {targetUid, close};
        return true;
    }

    isFadeWaiting() {
        if (this.isSceneHeld?.()) return true;
        if (!this.fadeDelayed) return false;
        const group = this.widgetManager.groups.get(FADE_OVERLAY_GROUP);
        for (const widget of group?.widgets.values() ?? []) {
            if (widget.onTimer?.[0] > 0 && !this.widgetManager.isEffectivelyHidden(widget.uid)) return true;
        }
        return false;
    }

    async runHeldFadeClose() {
        const held = this.heldFadeClose;
        if (!held || this.isFadeWaiting()) return;
        this.heldFadeClose = undefined;
        if (this.widgetManager.interfaceParents.get(held.targetUid)?.group === FADE_OVERLAY_GROUP) await held.close();
    }

    async processWidgetTimers() {
        await this.runHeldFadeClose();
        const sceneHeld = this.isSceneHeld?.();
        const root = this.widgetManager.root;
        if (!root?.initialized) return;
        for (const group of this.widgetManager.groups.values()) {
            if (this.widgetManager.root !== root) return;
            await this.runListeners(group, "onTimer", widget => {
                if (this.widgetManager.isEffectivelyHidden(widget.uid)) return false;
                if (sceneHeld && widget.uid >>> 16 === FADE_OVERLAY_GROUP) {
                    this.fadeDelayed = true;
                    return false;
                }
                return true;
            });
        }
    }

    async runListeners(root, eventType, includesWidget) {
        const events = [];
        for (const widget of root.widgets.values()) {
            const args = widget[eventType];
            if (args?.[0] > 0 && includesWidget(widget)) events.push({widget, args});
        }
        for (const {widget, args} of events) {
            if (root !== this.widgetManager.groups.get(root.groupId)) return;
            if (widget[eventType] !== args || this.widgetManager.getWidgetByUid(widget.uid) !== widget ||
                !includesWidget(widget)) continue;
            await this.executeScriptListener(widget, args, undefined, undefined, eventType);
        }
    }
}
