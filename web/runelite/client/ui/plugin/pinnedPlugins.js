// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
import { RuneLiteConfig } from "../../config/RuneLiteConfig.js";
export function getPinnedPlugins(configManager) {
    const raw = configManager.getConfig(RuneLiteConfig).pinnedPlugins() ?? "";
    return new Set(raw.split(",").map((name) => name.trim()).filter(Boolean));
}
export function setPluginPinned(configManager, name, pinned) {
    const names = getPinnedPlugins(configManager);
    if (pinned) names.add(name);
    else names.delete(name);
    configManager.setConfigValue(RuneLiteConfig, "pinnedPlugins", [
        ...names
    ].sort().join(","));
}
export function comparePlugins(a, b, needle) {
    if (a.pinned !== b.pinned) return a.pinned ? -1 : 1;
    if (needle) {
        const rank = (name) => {
            const lower = name.toLowerCase();
            if (lower === needle) return 0;
            if (lower.split(/\s+/).some((word) => word.startsWith(needle))) return 1;
            if (lower.includes(needle)) return 2;
            return 3;
        };
        const byRank = rank(a.name) - rank(b.name);
        if (byRank !== 0) return byRank;
    }
    return a.name.localeCompare(b.name);
}
