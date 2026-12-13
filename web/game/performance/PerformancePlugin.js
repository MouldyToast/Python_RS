// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
import { ConfigManager } from "../../runelite/client/config/ConfigManager.js";
import { Plugin } from "../../runelite/client/plugins/Plugin.js";
import { CLIENT_TOKEN, inject } from "../../runelite/client/plugins/PluginInjector.js";
import { MapManager } from "../MapManager.js";
import { setMapSquareCacheLimit } from "../worker/MapSquareCache.js";
import { setSceneChunkCacheLimits } from "../../render/loader/SceneChunkCache.js";
import { PerformanceConfig, PerformanceMode } from "./PerformanceConfig.js";
import {
    clearAutoProbeCache,
    getPerformancePolicy,
    initPerformancePolicy,
    refreshPerformancePolicy,
    subscribePerformancePolicy,
} from "./PerformancePolicy.js";

/** Applies the tier to the renderer/client state that can change without a reload. */
function applyPolicyToClient(client, policy) {
    MapManager.lowEnd = policy.nearbyOnlyMaps;
    setMapSquareCacheLimit(policy.mapSquareCacheLimit);
    setSceneChunkCacheLimits(policy.sceneChunkMaxSquares, policy.sceneChunkMaxBytes);
    client?.worldRenderer?.applyPerformancePolicy?.(policy);
}

/**
 * The single saved graphics preset. Replaces the old Low-end Device plugin (its explicit
 * setting is migrated to Low in PerformancePolicy) and feeds every performance gate.
 */
export class PerformancePlugin extends Plugin {
    static descriptor = {
        name: "Performance",
        description:
            "One graphics preset for low-end PCs: Auto, Low, Medium or High, with scene-resolution, " +
            "draw-distance and FPS overrides. Mobile memory limits still apply on High.",
        tags: ["graphics", "performance", "fps", "low detail", "mobile"],
        enabledByDefault: true,
        toggleable: false,
        configKey: "performanceplugin",
    };

    static config = PerformanceConfig;

    configManager = inject(ConfigManager);
    client = inject(CLIENT_TOKEN);
    unsubscribe;

    async startUp() {
        initPerformancePolicy(this.configManager);
        applyPolicyToClient(this.client, getPerformancePolicy());
        this.unsubscribe = subscribePerformancePolicy((policy) => applyPolicyToClient(this.client, policy));
    }

    async shutDown() {
        this.unsubscribe?.();
        this.unsubscribe = undefined;
    }

    setEnabledState(enabled) {
        super.setEnabledState(enabled);
        if (enabled) {
            initPerformancePolicy(this.configManager);
            applyPolicyToClient(this.client, getPerformancePolicy());
        } else {
            refreshPerformancePolicy();
            applyPolicyToClient(this.client, getPerformancePolicy());
        }
    }

    onConfigChanged(event) {
        if (event.getGroup() !== PerformanceConfig.group) return;
        if (event.getKey() === "mode" && this.configManager.getConfig(PerformanceConfig).mode() === PerformanceMode.AUTO) {
            // Selecting Auto is the user's "re-detect" action: do not reuse an older probe tier.
            clearAutoProbeCache();
        }
        refreshPerformancePolicy();
        applyPolicyToClient(this.client, getPerformancePolicy());
    }
}
