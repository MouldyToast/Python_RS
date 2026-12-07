// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
export class PluginChanged {
    plugin;
    enabled;
    constructor(plugin, enabled) {
        this.plugin = plugin;
        this.enabled = enabled;
    }
    getPlugin() {
        return this.plugin;
    }
    isEnabled() {
        return this.enabled;
    }
}
