// TSPS CameraConfig keeps the RuneLite Camera plugin's original zoom group.
import { ConfigItem, ConfigGroup } from "../../../runelite/client/config/ConfigItem.js";
import { Plugin } from "../../../runelite/client/plugins/Plugin.js";
import { CLIENT_TOKEN, inject } from "../../../runelite/client/plugins/PluginInjector.js";

export const CameraConfig = ConfigGroup("zoom", {
    relaxCameraPitch: ConfigItem({
        name: "Expand pitch limit",
        description: "Allow the camera to tilt to the horizon and past vertical.",
        position: 3,
        default: false,
    }),
});

export class CameraPlugin extends Plugin {
    static descriptor = {
        name: "Camera",
        description: "Adjust the vertical camera limits.",
        tags: ["pitch", "zoom"],
        configKey: "camera",
    };
    static config = CameraConfig;

    client = inject(CLIENT_TOKEN);
    config = inject(CameraConfig);

    startUp() { this.apply(this.config.relaxCameraPitch()); }
    shutDown() { this.apply(false); }

    onConfigChanged(event) {
        if (event.getGroup() === CameraConfig.group && this.isStarted()) {
            this.apply(this.config.relaxCameraPitch());
        }
    }

    apply(enabled) {
        this.client.cameraPitchRelaxed = enabled;
        this.client.renderer?.setPitchRelaxed(enabled);
    }
}
