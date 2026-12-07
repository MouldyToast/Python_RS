// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
export const TOOLTIP_DELAY_MS = 750;
const OFFSET_X = 4;
const OFFSET_Y = 20;
const EDGE = 2;
export function nextTooltipTarget(eventTarget, current) {
    const next = eventTarget?.closest?.("[title]") ?? null;
    if (current && eventTarget && current.contains(eventTarget) && (!next || next === current || !current.contains(next))) {
        return "keep";
    }
    return next;
}
export function tooltipPosition(x, y, width, height, viewportWidth, viewportHeight) {
    let left = x + OFFSET_X;
    if (left + width > viewportWidth - EDGE) left = viewportWidth - EDGE - width;
    let top = y + OFFSET_Y;
    if (top + height > viewportHeight - EDGE) top = y - height - OFFSET_X;
    return {
        left: Math.max(EDGE, left),
        top: Math.max(EDGE, top)
    };
}
export function attachSidebarTooltips(element, show) {
    let target = null;
    let text = "";
    let timer;
    let x = 0;
    let y = 0;
    const leave = () => {
        window.clearTimeout(timer);
        if (target && target.getAttribute("title") === "") target.setAttribute("title", text);
        target = null;
        show(null);
    };
    const onOver = (event) => {
        const next = nextTooltipTarget(event.target, target);
        if (next === "keep") return;
        leave();
        if (!next || !element.contains(next)) return;
        const title = next.getAttribute("title") ?? "";
        if (!title) return;
        target = next;
        text = title;
        next.setAttribute("title", "");
        x = event.clientX;
        y = event.clientY;
        timer = window.setTimeout(() => {
            if (element.isConnected && element.contains(target)) show({ text, x, y });
        }, TOOLTIP_DELAY_MS);
    };
    const onMove = (event) => {
        x = event.clientX;
        y = event.clientY;
    };
    const onOut = (event) => {
        if (target && !target.contains(event.relatedTarget)) leave();
    };
    element.addEventListener("mouseover", onOver);
    element.addEventListener("mousemove", onMove);
    element.addEventListener("mouseout", onOut);
    element.addEventListener("mousedown", leave);
    element.addEventListener("wheel", leave, {
        passive: true
    });
    return () => {
        leave();
        element.removeEventListener("mouseover", onOver);
        element.removeEventListener("mousemove", onMove);
        element.removeEventListener("mouseout", onOut);
        element.removeEventListener("mousedown", leave);
        element.removeEventListener("wheel", leave);
    };
}

export function SidebarTooltip(root) {
    const tooltip = document.createElement("div");
    tooltip.className = "rl-tooltip";
    tooltip.setAttribute("role", "tooltip");
    return attachSidebarTooltips(root, shown => {
        if (!shown) {
            tooltip.remove();
            return;
        }
        tooltip.textContent = shown.text;
        root.append(tooltip);
        const { width, height } = tooltip.getBoundingClientRect();
        const { left, top } = tooltipPosition(shown.x, shown.y, width, height, innerWidth, innerHeight);
        tooltip.style.left = `${left}px`;
        tooltip.style.top = `${top}px`;
    });
}
