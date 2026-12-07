export function SidebarRail(buttons, selected, onClick) {
    const rail = document.createElement("nav");
    rail.className = "rl-sidebar-rail";
    rail.setAttribute("aria-label", "Sidebar");
    for (const button of buttons) {
        const item = document.createElement("button");
        const active = selected === button.tooltip;
        item.type = "button";
        item.className = `rl-sidebar-rail-button${active ? " active" : ""}`;
        item.setAttribute("aria-label", button.tooltip);
        item.title = button.tooltip;
        if (button.panel) item.setAttribute("aria-pressed", active);
        if (button.icon) item.append(button.icon({ label: button.tooltip }));
        else item.textContent = button.tooltip.slice(0, 1);
        item.addEventListener("click", () => onClick(button));
        rail.append(item);
    }
    return rail;
}
