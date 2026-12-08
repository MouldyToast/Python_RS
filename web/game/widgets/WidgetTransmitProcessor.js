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
    }

    recordVarpChange(id) {
        if (this.changedVarps.length === 32) {
            this.changedVarps.shift();
            this.overflow = true;
        }
        this.changedVarps.push(id);
    }

    triggerInitialVarTransmitForGroup(groupId) {
        const root = this.widgetManager.root;
        if (root?.groupId !== groupId) return;
        return this.runListeners(root, "onVarTransmit", widget => widget.varTransmitTriggers?.length > 0);
    }

    async processWidgetTransmits() {
        const root = this.widgetManager.root;
        if (!root?.initialized || !this.changedVarps.length) return;
        const {changedVarps, overflow} = this;
        this.clear();
        await this.runListeners(root, "onVarTransmit", widget => {
            if (this.widgetManager.isEffectivelyHidden(widget.uid)) return false;
            const triggers = widget.varTransmitTriggers;
            return overflow || !triggers?.length || triggers.some(id => changedVarps.includes(id));
        });
    }

    processWidgetTimers() {
        const root = this.widgetManager.root;
        if (root?.initialized) return this.runListeners(root, "onTimer", widget => !this.widgetManager.isEffectivelyHidden(widget.uid));
    }

    async runListeners(root, eventType, includesWidget) {
        const events = [];
        for (const widget of root.widgets.values()) {
            const args = widget[eventType];
            if (args?.[0] > 0 && includesWidget(widget)) events.push({widget, args});
        }
        for (const {widget, args} of events) {
            if (root !== this.widgetManager.root) return;
            if (widget[eventType] !== args || this.widgetManager.getWidgetByUid(widget.uid) !== widget ||
                !includesWidget(widget)) continue;
            await this.executeScriptListener(widget, args, undefined, undefined, eventType);
        }
    }
}
