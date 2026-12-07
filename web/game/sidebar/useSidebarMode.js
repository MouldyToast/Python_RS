import { RuneLiteConfig, SidebarMode } from "../../runelite/client/config/RuneLiteConfig.js";
import { dockedPanelFits } from "../../runelite/client/ui/SidebarLayout.js";

export function useSidebarMode(configManager, mobile, onChange) {
    const config = configManager.getConfig(RuneLiteConfig);
    const update = () => {
        const largeIcons = !mobile && config.largeSidebarIcons();
        const mode = mobile || !dockedPanelFits(window.innerWidth, largeIcons)
            ? SidebarMode.Overlay : config.sidebarMode();
        onChange({ mode, mobile, largeIcons });
    };

    const unsubscribe = configManager.addListener(event => {
        if (event.getGroup() === RuneLiteConfig.group) update();
    });
    window.addEventListener("resize", update);
    update();
    return {
        setMobile(next) {
            mobile = next;
            update();
        },
        dispose() {
            unsubscribe();
            window.removeEventListener("resize", update);
        },
    };
}
