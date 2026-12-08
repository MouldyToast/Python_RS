// Timer and var-transmit paths adapted from TSPS 50f1ef12f. See web/LICENSE-cache-model-reader.
export class WidgetTransmitProcessor {
    constructor(widgetManager, executeScriptListener) {
        this.widgetManager = widgetManager;
        this.executeScriptListener = executeScriptListener;
        this.clear();
    }

    clear() {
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
        this.clear();
        const visible = widget => !this.widgetManager.isEffectivelyHidden(widget.uid);
        const intersects = (triggers, values) => !triggers?.length || triggers.some(id => values.has(id));
        const changed = new Set(changedVarps);
        for (const group of this.widgetManager.groups.values()) {
            if (this.widgetManager.root !== root) return;
            if (changed.size) await this.runListeners(group, "onVarTransmit", widget =>
                visible(widget) && (overflow || intersects(widget.varTransmitTriggers, changed)));
            if (changedInventories.size) await this.runListeners(group, "onInvTransmit", widget =>
                visible(widget) && intersects(widget.invTransmitTriggers, changedInventories));
            if (changedStats.size) await this.runListeners(group, "onStatTransmit", widget =>
                visible(widget) && intersects(widget.statTransmitTriggers, changedStats));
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
