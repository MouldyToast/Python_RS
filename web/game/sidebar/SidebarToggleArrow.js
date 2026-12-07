import { runeliteImage } from "../../runelite/client/ui/runeliteImages.js";

const NEAR_EDGE = 25;

export function SidebarToggleArrow(viewport, store) {
    const zone = document.createElement("div");
    zone.className = "rl-sidebar-toggle-zone";
    const button = document.createElement("button");
    button.type = "button";
    button.className = "rl-sidebar-toggle";
    button.style.backgroundImage = `url(${runeliteImage("open_rs.png")})`;
    button.addEventListener("click", () => store.toggleCollapsed());

    const update = () => {
        const { collapsed } = store.getState();
        const label = collapsed ? "Open sidebar" : "Close sidebar";
        button.classList.toggle("close", !collapsed);
        button.setAttribute("aria-label", label);
        button.title = `${label} (Ctrl+F11)`;
    };
    const onPointerMove = ({ clientX, clientY }) => {
        const { right, top, bottom } = zone.getBoundingClientRect();
        zone.classList.toggle("near", clientX <= right && clientX >= right - NEAR_EDGE &&
            clientY >= top && clientY <= bottom);
    };
    const onLeave = () => zone.classList.remove("near");

    zone.append(button);
    viewport.append(zone);
    window.addEventListener("pointermove", onPointerMove);
    document.addEventListener("pointerleave", onLeave);
    const unsubscribe = store.subscribe(update);
    update();
    return () => {
        unsubscribe();
        window.removeEventListener("pointermove", onPointerMove);
        document.removeEventListener("pointerleave", onLeave);
        zone.remove();
    };
}
