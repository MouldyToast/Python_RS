// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
import { PluginChanged } from "../../api/events/index.js";
import { ConfigManager } from "../config/ConfigManager.js";
import { EventBus } from "../eventbus/EventBus.js";
import { ClientToolbar } from "../ui/ClientToolbar.js";
import { PluginInjector } from "./PluginInjector.js";
const ENABLED_GROUP = "runelite";
function slug(name) {
    return name.toLowerCase().replace(/[^a-z0-9]/g, "");
}
export class PluginManager {
    eventBus;
    configManager;
    plugins = new Map();
    pluginClasses = new Map();
    enabled = new Map();
    failures = new Map();
    lifecycleVersions = new Map();
    listeners = new Set();
    injector;
    constructor(eventBus, configManager) {
        this.eventBus = eventBus;
        this.configManager = configManager;
        this.injector = new PluginInjector(configManager);
        this.injector
            .provide(PluginManager, this)
            .provide(ConfigManager, configManager)
            .provide(EventBus, eventBus)
            .provide(ClientToolbar, new ClientToolbar());
    }
    getInjector() {
        return this.injector;
    }
    subscribe(listener) {
        this.listeners.add(listener);
        return () => this.listeners.delete(listener);
    }
    loadCorePlugins(classes) {
        for (const pluginClass of classes) {
            if (this.plugins.has(pluginClass)) continue;
            const plugin = this.injector.runWith(() => new pluginClass());
            this.plugins.set(pluginClass, plugin);
            this.pluginClasses.set(plugin, pluginClass);
            const enabled = this.readEnabled(pluginClass);
            this.enabled.set(pluginClass, enabled);
            plugin.setEnabledState(enabled);
        }
        for (const pluginClass of classes) {
            if (this.enabled.get(pluginClass)) {
                void this.startPlugin(pluginClass);
            }
        }
    }
    async setPluginEnabled(pluginOrClass, enabled) {
        const pluginClass = this.toClass(pluginOrClass);
        if (!pluginClass) return;
        if (!enabled && pluginClass.descriptor.toggleable === false) return;
        const current = this.enabled.get(pluginClass) ?? false;
        if (current === enabled) return;
        this.enabled.set(pluginClass, enabled);
        this.configManager.setConfiguration(ENABLED_GROUP, this.keyOf(pluginClass), String(enabled));
        const plugin = this.plugins.get(pluginClass);
        if (plugin) plugin.setEnabledState(enabled);
        this.notify();
        const operation = enabled ? this.startPlugin(pluginClass) : this.stopPlugin(pluginClass);
        const version = this.lifecycleVersions.get(pluginClass);
        await operation;
        if (this.lifecycleVersions.get(pluginClass) !== version || this.enabled.get(pluginClass) !== enabled) return;
        this.eventBus.post(new PluginChanged(plugin, enabled));
        this.notify();
    }
    isEnabled(pluginOrClass) {
        const pluginClass = this.toClass(pluginOrClass);
        return pluginClass ? this.enabled.get(pluginClass) ?? false : false;
    }
    getState(pluginOrClass) {
        const pluginClass = this.toClass(pluginOrClass);
        if (!pluginClass) return "disabled";
        if (this.failures.has(pluginClass)) return "failed";
        return this.isEnabled(pluginClass) ? "enabled" : "disabled";
    }
    getFailure(pluginClass) {
        return this.failures.get(pluginClass);
    }
    getPlugin(pluginClass) {
        return this.plugins.get(pluginClass);
    }
    getPluginClass(plugin) {
        return this.pluginClasses.get(plugin);
    }
    getDescriptor(pluginOrClass) {
        const pluginClass = this.toClass(pluginOrClass);
        return pluginClass ? pluginClass.descriptor : {
            name: ""
        };
    }
    getConfigDescriptor(pluginOrClass) {
        return this.toClass(pluginOrClass)?.config;
    }
    getPlugins() {
        return [
            ...this.plugins.values()
        ];
    }
    getPluginClasses() {
        return [
            ...this.plugins.keys()
        ];
    }
    getEnabledPlugins() {
        return this.getPluginClasses().filter((pluginClass) => this.enabled.get(pluginClass)).map((pluginClass) => this.plugins.get(pluginClass));
    }
    keyOf(pluginOrClass) {
        const pluginClass = this.toClass(pluginOrClass);
        if (!pluginClass) return "";
        return pluginClass.descriptor.configKey ?? slug(pluginClass.descriptor.name);
    }
    async startPlugin(pluginClass) {
        const plugin = this.plugins.get(pluginClass);
        if (!plugin || plugin.isStarted()) return;
        const version = (this.lifecycleVersions.get(pluginClass) ?? 0) + 1;
        this.lifecycleVersions.set(pluginClass, version);
        try {
            await plugin.start();
            if (this.lifecycleVersions.get(pluginClass) !== version || !plugin.isStarted() || !this.isEnabled(pluginClass)) return;
            this.eventBus.register(plugin);
            this.failures.delete(pluginClass);
        } catch (error) {
            if (this.lifecycleVersions.get(pluginClass) !== version) return;
            this.failures.set(pluginClass, error instanceof Error ? error.message : String(error));
            console.error(`[PluginManager] ${pluginClass.descriptor.name} failed to start`, error);
        }
        this.notify();
    }
    async stopPlugin(pluginClass) {
        const plugin = this.plugins.get(pluginClass);
        if (!plugin || !plugin.isStarted()) return;
        this.lifecycleVersions.set(pluginClass, (this.lifecycleVersions.get(pluginClass) ?? 0) + 1);
        this.eventBus.unregister(plugin);
        try {
            await plugin.stop();
        } catch (error) {
            console.error(`[PluginManager] ${pluginClass.descriptor.name} failed to stop`, error);
        }
    }
    readEnabled(pluginClass) {
        if (pluginClass.descriptor.toggleable === false) return true;
        const stored = this.configManager.getConfiguration(ENABLED_GROUP, this.keyOf(pluginClass));
        if (stored === undefined) return pluginClass.descriptor.enabledByDefault ?? true;
        return stored === "true";
    }
    toClass(pluginOrClass) {
        return typeof pluginOrClass === "function" ? pluginOrClass : this.pluginClasses.get(pluginOrClass);
    }
    notify() {
        for (const listener of this.listeners) {
            try {
                listener();
            } catch (error) {
                console.error("[PluginManager] listener failed", error);
            }
        }
    }
}
