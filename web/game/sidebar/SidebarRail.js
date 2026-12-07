export function SidebarRail(onClick) {
    const rail = document.createElement("nav");
    rail.className = "rl-sidebar-rail";
    rail.setAttribute("aria-label", "Sidebar");
    const items = new Map();

    function createItem(button) {
        const item = document.createElement("button");
        item.type = "button";
        item.className = "rl-sidebar-rail-button";
        item.setAttribute("aria-label", button.tooltip);
        item.title = button.tooltip;
        if (button.icon) {
            item.append(button.icon({ label: button.tooltip }));
        } else {
            const fallback = document.createElement("span");
            fallback.className = "rl-sidebar-icon-fallback";
            fallback.textContent = button.tooltip.slice(0, 1);
            item.append(fallback);
        }
        item.addEventListener("click", () => onClick(button));
        return item;
    }

    return {
        element: rail,
        update(buttons, selected) {
            for (const [button, item] of items) {
                if (buttons.includes(button)) continue;
                item.remove();
                items.delete(button);
            }

            let cursor = rail.firstElementChild;
            for (const button of buttons) {
                let item = items.get(button);
                if (!item) {
                    item = createItem(button);
                    items.set(button, item);
                }
                const active = selected === button.tooltip;
                item.classList.toggle("active", active);
                if (button.panel) item.setAttribute("aria-pressed", String(active));

                if (item !== cursor) rail.insertBefore(item, cursor);
                cursor = item.nextElementSibling;
            }
        },
    };
}
