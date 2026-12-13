import { initPerformancePolicy } from "../../game/performance/PerformancePolicy.js";
import { subscribeTick } from "../../network/serverConnection/timing.js";
import { GameStateChanged, GameTick } from "../api/events/index.js";
import { toRuneLiteGameState } from "../impl/GameStateMapping.js";
import { ConfigManager } from "./config/ConfigManager.js";
import { EventBus } from "./eventbus/EventBus.js";
import { CORE_PLUGINS } from "./plugins/index.js";
import { CLIENT_TOKEN } from "./plugins/PluginInjector.js";
import { PluginManager } from "./plugins/PluginManager.js";
import { ClientToolbar } from "./ui/ClientToolbar.js";

export class RuneLite {
    static instance;
    eventBus = new EventBus();

    constructor(client, loadPlugins) {
        this.client = client;
        this.loadPlugins = loadPlugins;
        this.configManager = new ConfigManager(this.eventBus);
        this.pluginManager = new PluginManager(this.eventBus, this.configManager);
        this.clientToolbar = this.pluginManager.getInjector().get(ClientToolbar);
    }

    static start(client, loadPlugins = true) {
        if (RuneLite.instance) return RuneLite.instance;
        const instance = new RuneLite(client, loadPlugins);
        RuneLite.instance = instance;
        instance.load();
        return instance;
    }

    load() {
        this.pluginManager.getInjector().provide(CLIENT_TOKEN, this.client);
        this.client.stateMachine.subscribe(({ to }) => {
            this.eventBus.post(new GameStateChanged(toRuneLiteGameState(to)));
        });
        subscribeTick(() => this.eventBus.post(new GameTick()));
        if (!this.loadPlugins) return;
        initPerformancePolicy(this.configManager);
        this.pluginManager.loadCorePlugins(CORE_PLUGINS);
        for (const plugin of this.pluginManager.getPlugins()) this.client.clientPlugins.add(plugin);
    }
}
