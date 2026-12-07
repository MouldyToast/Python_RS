export function ConfigPanel(descriptor, configManager) {
    const element = document.createElement("div");
    element.className = "rl-config-panel";
    const config = configManager.getConfig(descriptor);
    const updates = [];
    for (const [property, item] of Object.entries(descriptor.items)) {
        if (item.hidden) continue;
        const row = document.createElement("label");
        row.className = "rl-config-row";
        row.textContent = item.name;
        const control = document.createElement(item.enum ? "select" : item.textArea ? "textarea" : "input");
        if (item.enum) {
            for (const [label, value] of Object.entries(item.enum)) control.add(new Option(label, value));
        } else if (typeof item.default === "boolean") {
            control.type = "checkbox";
        }
        const warning = document.createElement("span");
        warning.className = "rl-config-warning";
        const update = () => {
            if (control.type === "checkbox") control.checked = config[property]();
            else if (control.value !== String(config[property]())) control.value = config[property]();
            warning.textContent = item.warning?.(configManager) ?? "";
            warning.hidden = !warning.textContent;
        };
        control.addEventListener("change", () => configManager.setConfigValue(
            descriptor, property, control.type === "checkbox" ? control.checked : control.value,
        ));
        row.append(control, warning);
        element.append(row);
        updates.push(update);
    }
    const refresh = () => updates.forEach(update => update());
    refresh();
    const unsubscribe = configManager.addListener(refresh);
    window.addEventListener("resize", refresh);
    return {
        element,
        dispose() {
            unsubscribe();
            window.removeEventListener("resize", refresh);
        },
    };
}
