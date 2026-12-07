// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
export function ConfigSection(options) {
    return options;
}
export function ConfigItem(options) {
    return options;
}
export function ConfigGroup(group, items, options) {
    return {
        group,
        items,
        sections: options?.sections,
        ...options?.viewLabels ? {
            viewLabels: options.viewLabels
        } : {}
    };
}
export function isConfigGroupDescriptor(value) {
    return typeof value === "object" && value !== null && typeof value.group === "string" && typeof value.items === "object";
}
