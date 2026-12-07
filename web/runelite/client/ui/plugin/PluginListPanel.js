import { RuneLiteConfig } from "../../config/RuneLiteConfig.js";
import { onConfigurationRequest, takePendingConfiguration } from "../../plugins/config/configurationRequests.js";
import { comparePlugins, getPinnedPlugins, setPluginPinned } from "./pinnedPlugins.js";
import { PluginConfigView } from "./PluginConfigView.js";
import { runeliteImage } from "../runeliteImages.js";
import { PluginListItem } from "./PluginListItem.js";

const CLIENT_NAME = "Python_RS";

function matches(pluginClass, needle) {
    const { name, description, tags } = pluginClass.descriptor;
    return [name, description ?? "", ...(tags ?? [])].join(" ").toLowerCase().includes(needle);
}

export function PluginListPanel(pluginManager, configManager) {
    const element = document.createElement("div");
    element.className = "rl-plugin-list";
    const search = document.createElement("input");
    search.type = "search";
    search.setAttribute("aria-label", "Search plugins");
    const searchBar = document.createElement("div");
    searchBar.className = "rl-plugin-search-bar";
    const searchLabel = document.createElement("label");
    searchLabel.className = "rl-plugin-search";
    const searchIcon = new Image(24, 24);
    searchIcon.className = "rl-plugin-search-icon";
    searchIcon.src = runeliteImage("search.png");
    searchIcon.alt = "";
    const clear = document.createElement("button");
    clear.className = "rl-plugin-search-clear";
    clear.type = "button";
    clear.textContent = "×";
    clear.setAttribute("aria-label", "Clear search");
    clear.addEventListener("click", clearSearch);
    searchLabel.append(searchIcon, search, clear);
    searchBar.append(searchLabel);
    const list = document.createElement("div");
    list.className = "rl-sidebar-scrollable rl-plugin-list-items";
    let configView;

    function clearSearch() {
        search.value = "";
        renderList();
        search.focus();
    }

    function renderList() {
        clear.hidden = !search.value;
        const needle = search.value.trim().toLowerCase();
        const pinned = getPinnedPlugins(configManager);
        const classes = pluginManager.getPluginClasses()
            .filter(pluginClass => !pluginClass.descriptor.hidden && matches(pluginClass, needle));
        const rowsForSort = classes.map(pluginClass => ({
            pluginClass, name: pluginClass.descriptor.name, pinned: pinned.has(pluginClass.descriptor.name),
        }));
        rowsForSort.sort((a, b) => comparePlugins(a, b, needle));
        const rows = [];
        if (CLIENT_NAME.toLowerCase().includes(needle)) {
            rows.push(PluginListItem({
                name: CLIENT_NAME,
                description: "Client settings",
                onOpenConfig: () => openConfig(CLIENT_NAME, RuneLiteConfig),
            }));
        }
        for (const { pluginClass } of rowsForSort) {
            const { name, description, toggleable } = pluginClass.descriptor;
            rows.push(PluginListItem({
                name,
                description,
                failure: pluginManager.getFailure(pluginClass),
                pinned: pinned.has(name),
                onPin: pin => setPluginPinned(configManager, name, pin),
                enabled: pluginManager.isEnabled(pluginClass),
                onToggle: toggleable === false ? undefined : enabled => pluginManager.setPluginEnabled(pluginClass, enabled),
                onOpenConfig: pluginClass.config ? () => openPluginConfig(pluginClass) : undefined,
            }));
        }
        if (!rows.length) {
            const empty = document.createElement("p");
            empty.className = "rl-sidebar-panel-copy";
            empty.textContent = `No plugins match “${search.value}”.`;
            rows.push(empty);
        }
        const focused = list.contains(document.activeElement) ? document.activeElement.getAttribute("aria-label") : null;
        list.replaceChildren(...rows);
        if (focused) Array.from(list.querySelectorAll("[aria-label]"))
            .find(button => button.getAttribute("aria-label") === focused)?.focus();
    }

    function back() {
        configView?.dispose();
        configView = undefined;
        element.replaceChildren(searchBar, list);
        renderList();
    }

    function openConfig(name, descriptor, plugin) {
        configView?.dispose();
        configView = PluginConfigView({
            name, descriptor, configManager, onBack: back, ...plugin,
        });
        element.replaceChildren(configView.element);
    }

    function openPluginConfig(pluginClass) {
        const { name, description, toggleable } = pluginClass.descriptor;
        openConfig(name, pluginClass.config, {
            description,
            onReset: () => pluginManager.getPlugin(pluginClass)?.resetConfiguration(),
            isEnabled: () => pluginManager.isEnabled(pluginClass),
            onToggle: toggleable === false ? undefined : enabled => pluginManager.setPluginEnabled(pluginClass, enabled),
            subscribe: listener => pluginManager.subscribe(listener),
        });
    }

    function showRequested(pluginClass) {
        if (pluginClass?.config) openPluginConfig(pluginClass);
    }

    search.addEventListener("input", renderList);
    search.addEventListener("keydown", event => {
        if (event.key !== "Escape" || !search.value) return;
        event.stopPropagation();
        clearSearch();
    });
    const unsubscribePlugins = pluginManager.subscribe(renderList);
    const unsubscribeConfig = configManager.addListener(event => {
        if (event.getGroup() === RuneLiteConfig.group) renderList();
    });
    const unsubscribeRequests = onConfigurationRequest(pluginClass => {
        takePendingConfiguration();
        showRequested(pluginClass);
    });
    back();
    showRequested(takePendingConfiguration());
    return {
        element,
        dispose() {
            configView?.dispose();
            unsubscribePlugins();
            unsubscribeConfig();
            unsubscribeRequests();
        },
    };
}
