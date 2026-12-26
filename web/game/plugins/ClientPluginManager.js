export class ClientPluginManager {
    #plugins = [];
    #implementers = new Map();

    add(plugin) {
        this.#plugins.push(plugin);
        this.#implementers.clear();
    }

    #implementing(hook) {
        let plugins = this.#implementers.get(hook);
        if (!plugins) {
            plugins = this.#plugins.filter(plugin => typeof plugin[hook] === "function");
            this.#implementers.set(hook, plugins);
        }
        return plugins;
    }

    widgetOverlays() {
        return [
            ...this.#plugins.flatMap(plugin => plugin.widgetOverlay && plugin.isStarted() ? [plugin.widgetOverlay] : []),
            ...this.#implementing("widgetOverlays").flatMap(plugin => plugin.widgetOverlays()),
        ];
    }

    transformMenuEntries(entries, context) {
        for (const plugin of this.#implementing("transformMenuEntries")) {
            entries = plugin.transformMenuEntries(entries, context);
        }
        return entries;
    }

    scenerySettings() {
        for (const plugin of this.#implementing("scenerySettings")) {
            const settings = plugin.scenerySettings();
            if (settings) return settings;
        }
    }

    roofCutawayEnabled() {
        return this.#implementing("roofCutawayEnabled").some(plugin => plugin.roofCutawayEnabled());
    }

    roofCutaway(context) {
        for (const plugin of this.#implementing("roofCutaway")) {
            const tiles = plugin.roofCutaway(context);
            if (tiles !== undefined) return tiles;
        }
    }
}
