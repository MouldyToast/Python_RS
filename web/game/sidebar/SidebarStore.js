// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
export class SidebarStore {
    persistence;
    listeners = new Set();
    state;
    lastSelected;
    constructor(persistence) {
        this.persistence = persistence;
        const saved = persistence?.load();
        this.state = {
            selected: saved?.open ? saved.selectedId : null,
            collapsed: saved?.collapsed === true
        };
        this.lastSelected = saved?.selectedId ?? null;
    }
    subscribe(listener) {
        this.listeners.add(listener);
        return () => this.listeners.delete(listener);
    }
    getState() {
        return this.state;
    }
    getLastSelected() {
        return this.lastSelected;
    }
    select(tooltip) {
        if (this.state.selected === tooltip) return;
        if (tooltip !== null) this.lastSelected = tooltip;
        this.update({
            ...this.state,
            selected: tooltip
        });
    }
    toggle(tooltip) {
        this.select(this.state.selected === tooltip ? null : tooltip);
    }
    setCollapsed(collapsed) {
        if (this.state.collapsed === collapsed) return;
        this.update({
            ...this.state,
            collapsed
        });
    }
    toggleCollapsed() {
        this.setCollapsed(!this.state.collapsed);
    }
    update(state) {
        this.state = state;
        this.persistence?.save({
            open: state.selected !== null,
            selectedId: state.selected ?? this.lastSelected,
            collapsed: state.collapsed
        });
        for (const listener of this.listeners)listener();
    }
}
