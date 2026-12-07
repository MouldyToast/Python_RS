import { ConfigManager } from "../../config/ConfigManager.js";
import { ClientToolbar } from "../../ui/ClientToolbar.js";
import { NavigationButton } from "../../ui/NavigationButton.js";
import { PluginListPanel } from "../../ui/plugin/PluginListPanel.js";
import { imageIcon, runeliteImage } from "../../ui/runeliteImages.js";
import { Plugin } from "../Plugin.js";
import { inject } from "../PluginInjector.js";
import { PluginManager } from "../PluginManager.js";
import { onConfigurationRequest } from "./configurationRequests.js";

export class ConfigPlugin extends Plugin {
    static descriptor = { name: "Configuration", hidden: true, configKey: "configplugin" };

    clientToolbar = inject(ClientToolbar);
    pluginManager = inject(PluginManager);
    configManager = inject(ConfigManager);

    startUp() {
        this.navButton = NavigationButton.builder()
            .tooltip("Configuration")
            .icon(imageIcon(runeliteImage("config_icon.png")))
            .priority(0)
            .panel(() => PluginListPanel(this.pluginManager, this.configManager))
            .build();
        this.clientToolbar.addNavigation(this.navButton);
        this.unsubscribeRequests = onConfigurationRequest(() => {
            this.clientToolbar.openPanel(this.navButton);
        });
    }

    shutDown() {
        this.unsubscribeRequests?.();
        if (this.navButton) this.clientToolbar.removeNavigation(this.navButton);
        this.navButton = undefined;
    }
}
