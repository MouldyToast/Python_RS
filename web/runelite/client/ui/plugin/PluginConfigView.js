import { ConfigPanel } from "../config/ConfigPanel.js";
import { PluginToggleButton } from "./PluginToggleButton.js";

function action(text, className, click) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = className;
    button.textContent = text;
    button.addEventListener("click", click);
    return button;
}

export function PluginConfigView({ name, description, descriptor, configManager, onBack, onReset,
    isEnabled, onToggle, subscribe }) {
    const element = document.createElement("div");
    element.className = "rl-plugin-config";
    const header = document.createElement("div");
    header.className = "rl-plugin-config-header";
    const back = action("", "rl-plugin-config-back", onBack);
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 12 20");
    svg.setAttribute("aria-hidden", "true");
    const chevron = document.createElementNS(svg.namespaceURI, "path");
    chevron.setAttribute("d", "M8.4 3.1 3.9 10l4.5 6.9");
    svg.append(chevron);
    back.append(svg);
    back.setAttribute("aria-label", "Back to plugins");
    back.title = "Back";
    const title = document.createElement("span");
    title.className = "rl-plugin-config-title";
    title.textContent = name;
    title.title = description ? `${name}:\n${description}` : name;
    header.append(back, title);

    let switchButton;
    function renderToggle() {
        const focused = document.activeElement === switchButton;
        switchButton?.remove();
        switchButton = PluginToggleButton({ name, enabled: isEnabled(), onToggle });
        header.append(switchButton);
        if (focused) switchButton.focus();
    }
    let detachToggle;
    if (onToggle) {
        renderToggle();
        detachToggle = subscribe(renderToggle);
    }

    const body = document.createElement("div");
    body.className = "rl-sidebar-scrollable rl-plugin-config-body";
    const footer = document.createElement("div");
    footer.className = "rl-plugin-config-buttons";
    footer.append(action("Reset", "rl-sidebar-text-button", () => {
        if (!window.confirm(`Reset every ${name} setting to its default?`)) return;
        configManager.setDefaultConfiguration(descriptor, true);
        onReset?.();
    }), action("Back", "rl-sidebar-text-button", onBack));
    const config = ConfigPanel({ descriptor, configManager, footer });
    body.append(config.element);
    element.append(header, body);

    return {
        element,
        dispose() {
            config.dispose();
            detachToggle?.();
        },
    };
}
