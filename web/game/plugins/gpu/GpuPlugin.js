// Adapted from TSPS client plugins. See ../../../runelite/LICENSE-TSPS.
import { ConfigItem, ConfigGroup } from "../../../runelite/client/config/ConfigItem.js";
import { Plugin } from "../../../runelite/client/plugins/Plugin.js";
import { CLIENT_TOKEN, inject } from "../../../runelite/client/plugins/PluginInjector.js";

export const GpuConfig = ConfigGroup("gpu", {
    hideUnrelatedMaps: ConfigItem({
        name: "Hide unrelated maps",
        description: "Hide unrelated map areas you shouldn't see. " +
            "While 117 HD is on, its own Hide unrelated areas applies instead.",
        position: 2,
        default: true,
    }),
});

export class GpuPlugin extends Plugin {
    static descriptor = {
        name: "GPU",
        description: "Control the visibility of unrelated map areas.",
        tags: ["gpu", "graphics", "maps"],
        enabledByDefault: false,
        configKey: "gpuplugin",
    };
    static config = GpuConfig;

    client = inject(CLIENT_TOKEN);
    config = inject(GpuConfig);

    startUp() {
        this.refresh();
    }

    shutDown() {
        this.current = undefined;
        this.client.worldRenderer?.scheduleInteractionFrame?.();
    }

    onConfigChanged(event) {
        if (event.getGroup() === GpuConfig.group) this.refresh();
    }

    refresh() {
        this.current = {hideUnrelatedMaps: this.config.hideUnrelatedMaps() ?? true};
        this.client.worldRenderer?.scheduleInteractionFrame?.();
    }

    gpuSettings() {
        return this.isEnabled() ? this.current : undefined;
    }
}
