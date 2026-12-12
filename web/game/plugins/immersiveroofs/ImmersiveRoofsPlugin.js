// Adapted from TSPS 066ce66f. See web/runelite/LICENSE-TSPS.
import { Plugin } from "../../../runelite/client/plugins/Plugin.js";
import { findCutawayTiles } from "./RoofFootprints.js";

export class ImmersiveRoofsPlugin extends Plugin {
    static descriptor = {
        name: "Immersive Roofs",
        description: "Hide upper floors of buildings you are inside or hover over when Hide roofs is off.",
        tags: ["roof", "rendering", "building"],
        enabledByDefault: false,
        configKey: "immersiveroofs",
    };

    roofCutawayEnabled() {
        return this.isEnabled();
    }

    roofCutaway(context) {
        return this.isEnabled() ? findCutawayTiles(context) : undefined;
    }
}
