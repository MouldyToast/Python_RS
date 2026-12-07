// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
import { inject } from "./PluginInjector.js";
import { PluginManager } from "./PluginManager.js";
export class Plugin {
    static descriptor = {
        name: ""
    };
    static config;
    started = false;
    pluginEnabled;
    constructor() {
        this.pluginEnabled = this.constructor.descriptor.enabledByDefault ?? true;
    }
    async start() {
        if (this.started) return;
        this.started = true;
        await this.startUp();
    }
    async stop() {
        if (!this.started) return;
        this.started = false;
        await this.shutDown();
    }
    isStarted() {
        return this.started;
    }
    isEnabled() {
        return this.pluginEnabled;
    }
    setEnabledState(enabled) {
        this.pluginEnabled = enabled;
    }
    async setPluginEnabled(enabled) {
        try {
            await inject(PluginManager).setPluginEnabled(this, enabled);
        } catch  {
            this.setEnabledState(enabled);
        }
    }
    getName() {
        return this.constructor.descriptor.name;
    }
    resetConfiguration() {}
    async startUp() {}
    async shutDown() {}
}
