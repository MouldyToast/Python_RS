// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
import { isConfigGroupDescriptor } from "../config/ConfigItem.js";
import { ConfigManager } from "../config/ConfigManager.js";
import { ClientToolbar } from "../ui/ClientToolbar.js";
export class PluginInjector {
    configManager;
    singletons = new Map();
    constructor(configManager) {
        this.configManager = configManager;
    }
    provide(token, instance) {
        this.singletons.set(token, instance);
        return this;
    }
    get(token) {
        if (isConfigGroupDescriptor(token)) {
            return this.configManager.getConfig(token);
        }
        if (!this.singletons.has(token)) {
            const name = typeof token === "function" ? token.name : String(token);
            throw new Error(`[PluginInjector] no binding for ${name}`);
        }
        return this.singletons.get(token);
    }
    runWith(fn) {
        const previous = currentInjector;
        currentInjector = this;
        try {
            return fn();
        } finally{
            currentInjector = previous;
        }
    }
}
let currentInjector;
let fallbackInjector;
export const CLIENT_TOKEN = "Client";
export function inject(token) {
    const injector = currentInjector ?? (fallbackInjector ??= createFallbackInjector());
    return injector.get(token);
}
function createFallbackInjector() {
    const configManager = new ConfigManager(undefined);
    return new PluginInjector(configManager).provide(ConfigManager, configManager).provide(ClientToolbar, new ClientToolbar());
}
