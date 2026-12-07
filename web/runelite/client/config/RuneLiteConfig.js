import { ConfigGroup, ConfigItem } from "./ConfigItem.js";
import { dockedMinWidth, dockedPanelFits } from "../ui/SidebarLayout.js";

export const SidebarMode = Object.freeze({ Docked: "docked", Overlay: "overlay" });

export const RuneLiteConfig = ConfigGroup("runelite", {
    sidebarMode: ConfigItem({
        keyName: "sidebarMode",
        name: "Sidebar panels",
        description: "Choose whether panels dock beside the game or open over it.",
        enum: SidebarMode,
        default: SidebarMode.Docked,
        position: 0,
        warning: (manager) => {
            const largeIcons = manager.getConfig(RuneLiteConfig).largeSidebarIcons();
            if (!dockedPanelFits(window.innerWidth, largeIcons)) {
                return `This window is narrower than ${dockedMinWidth(largeIcons)} px, so panels open over the game.`;
            }
        },
    }),
    largeSidebarIcons: ConfigItem({
        name: "Large sidebar icons",
        default: false,
        position: 0.5,
    }),
    pinnedPlugins: ConfigItem({ name: "Pinned plugins", hidden: true, default: "" }),
});
