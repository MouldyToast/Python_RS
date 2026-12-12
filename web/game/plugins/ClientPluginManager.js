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
