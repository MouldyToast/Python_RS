import { runeliteImage } from "../runeliteImages.js";
import { PluginToggleButton } from "./PluginToggleButton.js";

function iconButton(image, className, label, title, click) {
    const element = document.createElement("button");
    element.type = "button";
    element.className = className;
    element.setAttribute("aria-label", label);
    element.title = title;
    const icon = new Image(18, 18);
    icon.src = runeliteImage(image);
    icon.alt = "";
    element.append(icon);
    element.addEventListener("click", click);
    return element;
}

export function PluginListItem({ name, description, failure, pinned, onPin, enabled, onToggle, onOpenConfig }) {
    const element = document.createElement("div");
    element.className = "rl-plugin-item";
    const row = document.createElement("div");
    row.className = "rl-plugin-item-row";

    const pin = onPin
        ? iconButton("star_on.png", `rl-plugin-item-pin${pinned ? " on" : ""}`,
            `${pinned ? "Unpin" : "Pin"} ${name}`, pinned ? "Unpin plugin" : "Pin plugin", () => onPin(!pinned))
        : document.createElement("span");
    if (onPin) pin.setAttribute("aria-pressed", !!pinned);
    else pin.className = "rl-plugin-item-pin";

    const label = document.createElement(onOpenConfig ? "button" : "span");
    label.className = "rl-plugin-item-name";
    label.textContent = name;
    label.title = description ? `${name}:\n${description}` : name;
    if (onOpenConfig) {
        label.type = "button";
        label.addEventListener("click", onOpenConfig);
    }

    const actions = document.createElement("span");
    actions.className = "rl-plugin-item-buttons";
    actions.append(onOpenConfig
        ? iconButton("config_edit_icon.png", "rl-plugin-item-cog", `${name} settings`,
            "Edit plugin configuration", onOpenConfig)
        : document.createElement("span"));
    actions.append(onToggle
        ? PluginToggleButton({ name, enabled, onToggle })
        : document.createElement("span"));

    row.append(pin, label, actions);
    element.append(row);
    if (failure) {
        const notice = document.createElement("span");
        notice.className = "rl-plugin-item-failure";
        notice.textContent = `Failed: ${failure}`;
        element.append(notice);
    }
    return element;
}
