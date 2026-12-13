import { GameState } from "./login/GameState.js";
import { isDisplayFpsOn } from "./performance/DisplayFps.js";
import { Canvas } from "../ui/Canvas.js";
import { useResponsiveGameframe } from "./useResponsiveGameframe.js";
import { useSidebarVisible } from "./useSubscribedGameState.js";
import { Sidebar } from "./sidebar/Sidebar.js";
import { SidebarToggleArrow } from "./sidebar/SidebarToggleArrow.js";

export function GameContainer(root, osrsClient, renderer) {
    const viewport = root.querySelector(".game-viewport");
    Canvas(viewport.querySelector(".game-canvas-stage"), renderer);
    const { stateMachine, sidebar, runeLite } = osrsClient;
    const fpsCounter = document.createElement("div");
    fpsCounter.className = "fps-counter";
    fpsCounter.hidden = true;
    viewport.append(fpsCounter);
    const updateFpsCounter = () => {
        const shown = stateMachine.getState() === GameState.LOGGED_IN && isDisplayFpsOn(runeLite.configManager);
        fpsCounter.hidden = !shown;
        const fps = shown ? String(Math.round(renderer.stats.frameTimeFps)) : "";
        if (fpsCounter.textContent !== fps) fpsCounter.textContent = fps;
    };
    const fpsTimer = setInterval(updateFpsCounter, 250);
    const detachFpsConfig = runeLite.configManager.addListener(updateFpsCounter);
    const detachFpsState = stateMachine.subscribe(updateFpsCounter);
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
        clearInterval(fpsTimer);
        detachFpsConfig();
        detachFpsState();
        fpsCounter.remove();
        unsubscribeSidebarVisible();
        detachResponsiveGameframe();
        unmountSidebar();
    };
}
