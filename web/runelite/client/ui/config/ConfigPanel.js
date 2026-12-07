const DEFAULT_SECTION = "";

function orderItems(descriptor) {
    return Object.entries(descriptor.items)
        .filter(([, item]) => !item.hidden)
        .map(([property, item], index) => ({ property, item, section: item.section ?? DEFAULT_SECTION, index }))
        .sort((a, b) => {
            const position = entry => entry.section === DEFAULT_SECTION ? -1 : descriptor.sections?.[entry.section]?.position ?? 0;
            return position(a) - position(b) || (a.item.position ?? a.index) - (b.item.position ?? b.index);
        });
}

function groupBySection(descriptor, items) {
    const groups = new Map();
    for (const entry of items) {
        if (!groups.has(entry.section)) {
            groups.set(entry.section, { section: descriptor.sections?.[entry.section], items: [] });
        }
        groups.get(entry.section).items.push(entry);
    }
    return groups.values();
}

export function configTooltip(name, description) {
    return description ? `${name}:\n${description}` : undefined;
}

function ConfigField(descriptor, configManager, config, { property, item }) {
    const element = document.createElement("div");
    element.className = "rl-config-item";
    if (item.description) element.title = configTooltip(item.name, item.description);

    const row = document.createElement("label");
    row.className = "rl-config-row";
    const name = document.createElement("span");
    name.className = "rl-config-name";
    name.textContent = item.name;
    const field = document.createElement("span");
    field.className = "rl-config-control";
    const control = document.createElement(item.enum ? "select" : item.textArea ? "textarea" : "input");
    if (item.enum) {
        for (const label of Object.keys(item.enum)) control.add(new Option(item.enumLabels?.[label] ?? label, label));
    } else if (typeof item.default === "boolean") {
        control.type = "checkbox";
    } else if (typeof item.default === "number") {
        control.type = "number";
        if (item.range?.min !== undefined) control.min = item.range.min;
        if (item.range?.max !== undefined) control.max = item.range.max;
        if (item.step !== undefined) control.step = item.step;
    } else {
        row.classList.add("below");
        if (item.textArea) {
            control.className = "rl-sidebar-textarea";
            control.rows = 3;
        } else {
            control.type = item.secret ? "password" : "text";
        }
    }
    field.append(control);
    row.append(name, field);
    element.append(row);

    if (item.description) {
        const description = document.createElement("span");
        description.className = "rl-config-description";
        description.textContent = item.description;
        element.append(description);
    }
    const disabledReason = document.createElement("span");
    const warning = document.createElement("span");
    disabledReason.className = warning.className = "rl-config-warning";
    element.append(disabledReason, warning);

    function update() {
        const value = config[property]();
        if (control.type === "checkbox") {
            control.checked = value === true;
        } else {
            const selection = item.enum && Object.keys(item.enum)
                .find(label => String(item.enum[label]) === String(value));
            const text = selection ?? String(value);
            if (control.value !== text) control.value = text;
        }
        control.disabled = item.disabled?.() === true;
        disabledReason.textContent = control.disabled ? item.disabledReason ?? "" : "";
        disabledReason.hidden = !disabledReason.textContent;
        warning.textContent = (typeof item.warning === "function" ? item.warning(configManager) : item.warning) ?? "";
        warning.hidden = !warning.textContent;
    }

    control.addEventListener(item.enum || control.type === "checkbox" ? "change" : "input", () => {
        let value = control.value;
        if (item.enum) value = item.enum[value] ?? value;
        else if (control.type === "checkbox") value = control.checked;
        else if (control.type === "number") value = Number.isFinite(Number(value)) ? Number(value) : item.default;
        configManager.setConfigValue(descriptor, property, value);
    });
    return { element, update };
}

export function ConfigPanel({ descriptor, configManager, footer }) {
    const element = document.createElement("div");
    element.className = "rl-config-panel";
    const config = configManager.getConfig(descriptor);
    const fields = [];

    for (const { section, items } of groupBySection(descriptor, orderItems(descriptor))) {
        const group = document.createElement("div");
        group.className = "rl-config-group";
        const groupFields = items.map(item => ConfigField(descriptor, configManager, config, item));
        fields.push(...groupFields);
        if (section) {
            const title = document.createElement("button");
            title.type = "button";
            title.className = "rl-config-section-title";
            title.textContent = section.name;
            const toggle = closed => {
                title.classList.toggle("closed", closed);
                title.setAttribute("aria-expanded", String(!closed));
                for (const field of groupFields) field.element.hidden = closed;
            };
            toggle(section.closedByDefault === true);
            title.addEventListener("click", () => toggle(title.getAttribute("aria-expanded") === "true"));
            group.append(title);
        }
        group.append(...groupFields.map(field => field.element));
        element.append(group);
    }
    if (!fields.length) {
        const empty = document.createElement("p");
        empty.className = "rl-sidebar-panel-copy";
        empty.textContent = "This plugin has no settings.";
        element.append(empty);
    }
    if (footer) element.append(footer);
    const refresh = () => fields.forEach(field => field.update());
    const unsubscribe = configManager.addListener(event => {
        if (event.getGroup() === descriptor.group) refresh();
    });
    const dynamic = Object.values(descriptor.items).some(item => typeof item.warning === "function");
    if (dynamic) window.addEventListener("resize", refresh);
    refresh();
    return {
        element,
        dispose() {
            unsubscribe();
            if (dynamic) window.removeEventListener("resize", refresh);
        },
    };
}
