// A navigation panel mounts its DOM element and may return a disposal callback for subscriptions.
export function SidebarPanel(button) {
    const element = document.createElement("section");
    element.className = "rl-sidebar-panel";
    element.setAttribute("aria-label", button.tooltip);
    const body = document.createElement("div");
    body.className = "rl-sidebar-panel-body";
    const panel = button.panel();
    body.append(panel.element);
    element.append(body);
    return { element, dispose: panel.dispose };
}
