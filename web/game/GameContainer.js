import { Canvas } from "../ui/Canvas.js";
import { useResponsiveGameframe } from "./useResponsiveGameframe.js";
import { useSidebarVisible } from "./useSubscribedGameState.js";
import { Sidebar } from "./sidebar/Sidebar.js";
import { SidebarToggleArrow } from "./sidebar/SidebarToggleArrow.js";

export function GameContainer(root, osrsClient, renderer) {
    const viewport = root.querySelector(".game-viewport");
    Canvas(viewport.querySelector(".game-canvas-stage"), renderer);
    const { stateMachine, sidebar, runeLite } = osrsClient;
    let mobile;
    let sidebarView;
    let detachArrow;

    const detachResponsiveGameframe = useResponsiveGameframe(next => {
        mobile = next;
        viewport.classList.toggle("game-viewport-mobile", mobile);
        sidebarView?.setMobile(mobile);
    });

    function unmountSidebar() {
        detachArrow?.();
        sidebarView?.dispose();
        detachArrow = undefined;
        sidebarView = undefined;
    }

    const unsubscribeSidebarVisible = useSidebarVisible(stateMachine, visible => {
        if (visible && !sidebarView) {
            detachArrow = SidebarToggleArrow(viewport, sidebar);
            sidebarView = Sidebar(root, {
                toolbar: runeLite.clientToolbar,
                store: sidebar,
                configManager: runeLite.configManager,
                mobile,
            });
        } else if (!visible) {
            unmountSidebar();
        }
    });

    return () => {
        unsubscribeSidebarVisible();
        detachResponsiveGameframe();
        unmountSidebar();
    };
}
