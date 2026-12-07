// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
export function sidebarShortcut(event) {
    if (!event.ctrlKey || event.altKey || event.shiftKey || event.metaKey) return null;
    if (event.key === "F11") return "toggleSidebar";
    if (event.key === "F12") return "togglePanel";
    return null;
}
export function togglePanel(store, buttons) {
    const { selected, collapsed } = store.getState();
    const open = buttons.some((button) => button.tooltip === selected && button.panel);
    if (open && !collapsed) {
        store.select(null);
        return;
    }
    const last = store.getLastSelected();
    const target = buttons.find((button) => button.tooltip === last && button.panel) ?? buttons.find((button) => button.panel);
    store.setCollapsed(false);
    if (target) store.select(target.tooltip);
}
