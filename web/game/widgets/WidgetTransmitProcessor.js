// Timer, chat and var-transmit paths adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
export const FADE_OVERLAY_GROUP = 174;
const MOUSE_FOLLOWING_TIMERS = new Set([4725]);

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
        this.pendingByGroup = new WeakMap();
        this.lastChatCycleByWidget = new WeakMap();
        this.chatCycle = 0;
        this.lastMiscCycleByWidget = new WeakMap();
        this.miscCycle = 0;
        this.mouseFollowingInput = undefined;
        this.clearChanges();
    }

    clearChanges() {
        this.changedVarps = [];
        this.overflow = false;
        this.changedInventories = new Set();
        this.changedStats = new Set();
    }

    markChatTransmit() {
        this.chatCycle++;
    }

    markMiscTransmit() {
        this.miscCycle++;
    }

    recordVarpChange(id) {
        if (this.changedVarps.length === 32) {
            this.changedVarps.shift();
            this.overflow = true;
        }
        this.changedVarps.push(id);
    }

    triggerInitialVarTransmitForGroup(groupId) {
        const group = this.widgetManager.groups.get(groupId);
        if (!group) return;
        return this.runListeners(group, "onVarTransmit", widget => widget.varTransmitTriggers?.length > 0);
    }

    async processWidgetTransmits() {
        const root = this.widgetManager.root;
        if (!root?.initialized) return;
        const {changedVarps, overflow, changedInventories, changedStats, chatCycle, miscCycle} = this;
        this.clearChanges();
        const visible = widget => !this.widgetManager.isEffectivelyHidden(widget.uid);
        const intersects = (triggers, values) => !triggers?.length || triggers.some(id => values.has(id));
        const hosts = new Map([...this.widgetManager.interfaceParents].map(([uid, parent]) => [parent.group, uid]));
        for (const group of this.widgetManager.groups.values()) {
            if (this.widgetManager.root !== root) return;
            const chat = chatCycle && this.processCycleTransmit(
                group, "onChatTransmit", this.lastChatCycleByWidget, chatCycle, visible);
            if (chat) await chat;
            const misc = miscCycle && this.processCycleTransmit(
                group, "onMiscTransmit", this.lastMiscCycleByWidget, miscCycle, visible);
            if (misc) await misc;
            if (this.widgetManager.root !== root || this.widgetManager.groups.get(group.groupId) !== group) continue;
            const pending = this.pendingByGroup.get(group);
            if (!pending && !changedVarps.length && !changedInventories.size && !changedStats.size) continue;
            const varps = new Set([...(pending?.varps ?? []), ...changedVarps]);
            const inventories = new Set([...(pending?.inventories ?? []), ...changedInventories]);
            const stats = new Set([...(pending?.stats ?? []), ...changedStats]);
            const varpCount = overflow ? 33 : Math.min(33, (pending?.varpCount ?? 0) + changedVarps.length);
            const refreshVarps = varpCount > 32;
            const host = hosts.get(group.groupId);
            // TSPS leaves a hidden mount's transmit cursors untouched until it is visible.
            if (host !== undefined && this.widgetManager.isEffectivelyHidden(host)) {
                this.pendingByGroup.set(group, {varps: refreshVarps ? new Set() : varps, inventories, stats, varpCount});
                continue;
            }
            this.pendingByGroup.delete(group);
            if (varps.size || refreshVarps) await this.runListeners(group, "onVarTransmit", widget =>
                visible(widget) && (refreshVarps || intersects(widget.varTransmitTriggers, varps)));
            if (inventories.size) await this.runListeners(group, "onInvTransmit", widget =>
                visible(widget) && intersects(widget.invTransmitTriggers, inventories));
            if (stats.size) await this.runListeners(group, "onStatTransmit", widget =>
                visible(widget) && intersects(widget.statTransmitTriggers, stats));
        }
    }

    processCycleTransmit(group, event, lastCycle, cycle, visible) {
        const pending = new Set();
        for (const widget of group.widgets.values()) {
            if (!widget[event]?.[0] || (lastCycle.get(widget) ?? 0) >= cycle || !visible(widget)) continue;
            lastCycle.set(widget, cycle);
            pending.add(widget);
        }
        if (pending.size) {
            return this.runListeners(group, event, widget => pending.has(widget) && visible(widget));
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
