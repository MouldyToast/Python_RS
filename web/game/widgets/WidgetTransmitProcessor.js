// Timer and var-transmit paths adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
export class WidgetTransmitProcessor {
    constructor(widgetManager, executeScriptListener) {
        this.widgetManager = widgetManager;
        this.executeScriptListener = executeScriptListener;
        this.clear();
    }

    clear() {
        this.pendingByGroup = new WeakMap();
        this.clearChanges();
    }

    clearChanges() {
        this.changedVarps = [];
        this.overflow = false;
        this.changedInventories = new Set();
        this.changedStats = new Set();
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
        const {changedVarps, overflow, changedInventories, changedStats} = this;
        this.clearChanges();
        const visible = widget => !this.widgetManager.isEffectivelyHidden(widget.uid);
        const intersects = (triggers, values) => !triggers?.length || triggers.some(id => values.has(id));
        const hosts = new Map([...this.widgetManager.interfaceParents].map(([uid, parent]) => [parent.group, uid]));
        for (const group of this.widgetManager.groups.values()) {
            if (this.widgetManager.root !== root) return;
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

    async processWidgetTimers() {
        const root = this.widgetManager.root;
        if (!root?.initialized) return;
        for (const group of this.widgetManager.groups.values()) {
            if (this.widgetManager.root !== root) return;
            await this.runListeners(group, "onTimer", widget => !this.widgetManager.isEffectivelyHidden(widget.uid));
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
