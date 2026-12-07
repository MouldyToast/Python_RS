// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
export class NavigationButton {
    tooltip;
    icon;
    priority;
    panel;
    onClick;
    constructor(builder) {
        this.tooltip = builder.values.tooltip;
        this.icon = builder.values.icon;
        this.priority = builder.values.priority;
        this.panel = builder.values.panel;
        this.onClick = builder.values.onClick;
    }
    static builder() {
        return new NavigationButtonBuilder((builder) => new NavigationButton(builder));
    }
    getTooltip() {
        return this.tooltip;
    }
    getPriority() {
        return this.priority;
    }
    getPanel() {
        return this.panel;
    }
}
export class NavigationButtonBuilder {
    create;
    values = {
        tooltip: "",
        priority: 0
    };
    constructor(create) {
        this.create = create;
    }
    tooltip(tooltip) {
        this.values.tooltip = tooltip;
        return this;
    }
    icon(icon) {
        this.values.icon = icon;
        return this;
    }
    priority(priority) {
        this.values.priority = priority;
        return this;
    }
    panel(panel) {
        this.values.panel = panel;
        return this;
    }
    onClick(onClick) {
        this.values.onClick = onClick;
        return this;
    }
    build() {
        return this.create(this);
    }
}
