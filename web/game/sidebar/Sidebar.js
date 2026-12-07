import { SidebarPanel } from "./SidebarPanel.js";
import { SidebarRail } from "./SidebarRail.js";
import { SidebarTooltip } from "./SidebarTooltip.js";
import { sidebarShortcut, togglePanel } from "./sidebarShortcuts.js";
import { useSidebarMode } from "./useSidebarMode.js";

export function Sidebar(host, { toolbar, store, configManager, mobile }) {
    const root = document.createElement("div");
    const rail = SidebarRail(button => {
        button.onClick?.();
        if (button.panel) store.toggle(button.tooltip);
    });
    root.append(rail.element);
    let detachTooltips;
    let layout;
    let panel;
    let open;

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
        const next = collapsed ? undefined : buttons.find(button => button.tooltip === selected && button.panel);
        if (next !== open) {
            panel?.dispose?.();
            panel?.element.remove();
            open = next;
            panel = open ? SidebarPanel(open) : undefined;
            if (panel) root.prepend(panel.element);
        }
        if (collapsed) {
            detachTooltips?.();
            detachTooltips = undefined;
            root.remove();
            return;
        }
        rail.update(buttons, open?.tooltip);
        if (root.parentElement !== host) {
            host.append(root);
            detachTooltips = SidebarTooltip(root);
        }
        updateLayout();
    }

    const sidebarMode = useSidebarMode(configManager, mobile, state => {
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
    return {
        setMobile: sidebarMode.setMobile,
        dispose() {
            panel?.dispose?.();
            detachTooltips?.();
            sidebarMode.dispose();
            unsubscribeToolbar();
            unsubscribeStore();
            unsubscribeOpen();
            window.removeEventListener("keydown", onShortcut, true);
            window.removeEventListener("keydown", onEscape);
            root.remove();
        },
    };
}
