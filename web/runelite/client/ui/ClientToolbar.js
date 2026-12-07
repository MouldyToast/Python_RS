// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
export class ClientToolbar {
    buttons = new Set();
    listeners = new Set();
    openListeners = new Set();
    sorted = [];
    addNavigation(button) {
        if (this.buttons.has(button)) return;
        this.buttons.add(button);
        this.changed();
    }
    removeNavigation(button) {
        if (this.buttons.delete(button)) this.changed();
    }
    openPanel(button) {
        if (!this.buttons.has(button)) return;
        for (const listener of this.openListeners)listener(button);
    }
    getNavigations() {
        return this.sorted;
    }
    subscribe(listener) {
        this.listeners.add(listener);
        return () => this.listeners.delete(listener);
    }
    onOpenPanel(listener) {
        this.openListeners.add(listener);
        return () => this.openListeners.delete(listener);
    }
    changed() {
        this.sorted = [
            ...this.buttons
        ].sort((a, b) => a.priority - b.priority || a.tooltip.localeCompare(b.tooltip));
        for (const listener of this.listeners)listener();
    }
}
