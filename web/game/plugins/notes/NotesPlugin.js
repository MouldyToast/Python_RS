import { ConfigGroup, ConfigItem } from "../../../runelite/client/config/ConfigItem.js";
import { ConfigManager } from "../../../runelite/client/config/ConfigManager.js";
import { Plugin } from "../../../runelite/client/plugins/Plugin.js";
import { inject } from "../../../runelite/client/plugins/PluginInjector.js";
import { ClientToolbar } from "../../../runelite/client/ui/ClientToolbar.js";
import { createNotesNavigationButton } from "./NotesPanel.js";

export const NotesConfig = ConfigGroup("notes", {
    notes: ConfigItem({ name: "Notes", description: "Notes persisted locally.", textArea: true, default: "" }),
});

export class NotesPlugin extends Plugin {
    static descriptor = {
        name: "Notes",
        description: "Persistent local notes for client/plugin tasks.",
        tags: ["notes"],
        enabledByDefault: true,
        configKey: "notesplugin",
    };
    static config = NotesConfig;

    listeners = new Set();
    version = 0;
    configManager = inject(ConfigManager);
    clientToolbar = inject(ClientToolbar);
    config = this.configManager.getConfig(NotesConfig);

    startUp() {
        this.navButton = createNotesNavigationButton(this);
        this.clientToolbar.addNavigation(this.navButton);
    }

    shutDown() {
        if (this.navButton) this.clientToolbar.removeNavigation(this.navButton);
        this.navButton = undefined;
    }

    subscribe(listener) {
        this.listeners.add(listener);
        return () => this.listeners.delete(listener);
    }

    getState() {
        return { config: this.getConfig(), version: this.version };
    }

    getConfig() {
        return { enabled: this.isEnabled(), notes: this.config.notes() };
    }

    setConfig({ notes }) {
        if (notes !== undefined) this.configManager.setConfiguration(NotesConfig.group, "notes", notes);
    }

    onConfigChanged(event) {
        if (event.getGroup() === NotesConfig.group) {
            this.version++;
            for (const listener of this.listeners) listener();
        }
    }
}
