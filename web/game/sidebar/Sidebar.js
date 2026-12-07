import { SidebarPanel } from "./SidebarPanel.js";
import { SidebarRail } from "./SidebarRail.js";
import { SidebarTooltip } from "./SidebarTooltip.js";
import { sidebarShortcut, togglePanel } from "./sidebarShortcuts.js";
import { useSidebarMode } from "./useSidebarMode.js";

export function Sidebar(host, { toolbar, store, configManager, readMobileGameframe }) {
    const root = document.createElement("div");
    const detachTooltips = SidebarTooltip(root);
    let layout;
    let panel;
    let open;
    let rail;

    function updateLayout() {
        const { mode, mobile, largeIcons } = layout;
        root.className = `rl-sidebar ${mode}`;
        root.classList.toggle("open", !!open);
        root.classList.toggle("mobile", mobile);
        root.classList.toggle("large-icons", largeIcons);
    }

    function render() {
        const { selected, collapsed } = store.getState();
        const buttons = toolbar.getNavigations();
        const next = !collapsed && buttons.find(button => button.tooltip === selected && button.panel);
        if (next !== open) {
            panel?.dispose?.();
            panel?.element.remove();
            open = next;
            panel = open ? SidebarPanel(open) : undefined;
            if (panel) root.prepend(panel.element);
        }
        if (collapsed) {
            root.remove();
            return;
        }
        const focused = rail?.contains(document.activeElement) && document.activeElement.getAttribute("aria-label");
        rail?.remove();
        rail = SidebarRail(buttons, open?.tooltip, button => {
            button.onClick?.();
            if (button.panel) store.toggle(button.tooltip);
        });
        root.append(rail);
        if (root.parentElement !== host) host.append(root);
        updateLayout();
        if (focused) Array.from(rail.children).find(button => button.getAttribute("aria-label") === focused)?.focus();
    }

    const detachMode = useSidebarMode(configManager, readMobileGameframe, state => {
        layout = state;
        updateLayout();
    });
    const unsubscribeToolbar = toolbar.subscribe(render);
    const unsubscribeStore = store.subscribe(render);
    const unsubscribeOpen = toolbar.onOpenPanel(button => {
        store.setCollapsed(false);
        store.select(button.tooltip);
    });

    function onShortcut(event) {
        const shortcut = sidebarShortcut(event);
        if (!shortcut) return;
        event.preventDefault();
        event.stopPropagation();
        if (shortcut === "toggleSidebar") store.toggleCollapsed();
        else togglePanel(store, toolbar.getNavigations());
    }

    function onEscape(event) {
        const { selected, collapsed } = store.getState();
        if (event.key === "Escape" && selected !== null && !collapsed) store.select(null);
    }

    window.addEventListener("keydown", onShortcut, true);
    window.addEventListener("keydown", onEscape);
    render();
    return () => {
        panel?.dispose?.();
        detachTooltips();
        detachMode();
        unsubscribeToolbar();
        unsubscribeStore();
        unsubscribeOpen();
        window.removeEventListener("keydown", onShortcut, true);
        window.removeEventListener("keydown", onEscape);
        root.remove();
    };
}
