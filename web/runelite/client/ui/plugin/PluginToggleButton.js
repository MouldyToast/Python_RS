import { runeliteImage } from "../runeliteImages.js";

export function PluginToggleButton({ name, enabled, onToggle }) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = enabled ? "rl-switch on" : "rl-switch";
    button.setAttribute("role", "switch");
    button.setAttribute("aria-checked", enabled);
    button.setAttribute("aria-label", `${enabled ? "Disable" : "Enable"} ${name}`);
    button.title = enabled ? "Disable plugin" : "Enable plugin";
    const icon = new Image(25, 15);
    icon.src = runeliteImage("switcher_on.png");
    icon.alt = "";
    button.append(icon);
    button.addEventListener("click", () => onToggle(!enabled));
    return button;
}
