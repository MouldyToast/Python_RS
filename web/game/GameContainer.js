import { prefersMobileGameframe } from "../common/utils/DeviceUtil.js";
import { Canvas } from "../ui/Canvas.js";
import { isSidebarVisible } from "./useSubscribedGameState.js";
import { Sidebar } from "./sidebar/Sidebar.js";
import { SidebarToggleArrow } from "./sidebar/SidebarToggleArrow.js";

export function GameContainer(root, osrsClient, renderer) {
    const viewport = root.querySelector(".game-viewport");
    Canvas(viewport.querySelector(".game-canvas-stage"), renderer);
    const { stateMachine, sidebar, runeLite } = osrsClient;
    let detachSidebar;
    let detachArrow;

    function updateSidebar() {
        const visible = isSidebarVisible(stateMachine.getState(), false);
        if (visible && !detachSidebar) {
            detachArrow = SidebarToggleArrow(viewport, sidebar);
            detachSidebar = Sidebar(root, {
                toolbar: runeLite.clientToolbar,
                store: sidebar,
                configManager: runeLite.configManager,
                readMobileGameframe: prefersMobileGameframe,
            });
        } else if (!visible && detachSidebar) {
            detachArrow();
            detachSidebar();
            detachSidebar = undefined;
        }
    }

    stateMachine.subscribe(updateSidebar);
    updateSidebar();
}
