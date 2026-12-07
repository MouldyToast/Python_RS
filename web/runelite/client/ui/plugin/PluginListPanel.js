import { RuneLiteConfig } from "../../config/RuneLiteConfig.js";
import { onConfigurationRequest, takePendingConfiguration } from "../../plugins/config/configurationRequests.js";
import { comparePlugins, getPinnedPlugins, setPluginPinned } from "./pinnedPlugins.js";
import { PluginConfigView } from "./PluginConfigView.js";
import { runeliteImage } from "../runeliteImages.js";
import { PluginListItem } from "./PluginListItem.js";

export function PluginListPanel(pluginManager, configManager) {
    const element = document.createElement("div");
    element.className = "rl-plugin-list";
    const search = document.createElement("input");
    search.type = "search";
    search.placeholder = "Search plugins";
    search.setAttribute("aria-label", "Search plugins");
    search.addEventListener("keydown", event => {
        if (event.key !== "Escape" || !search.value) return;
        event.stopPropagation();
        search.value = "";
        renderList();
    });
    const searchBar = document.createElement("div");
    searchBar.className = "rl-plugin-search-bar";
    const searchLabel = document.createElement("label");
    searchLabel.className = "rl-plugin-search";
    const searchIcon = new Image(16, 16);
    searchIcon.className = "rl-plugin-search-icon";
    searchIcon.src = runeliteImage("search.png");
    searchIcon.alt = "";
    searchLabel.append(searchIcon, search);
    searchBar.append(searchLabel);
    const list = document.createElement("div");
    list.className = "rl-sidebar-scrollable rl-plugin-list-items";
    let configView;

    function renderList() {
        const needle = search.value.trim().toLowerCase();
        const pinned = getPinnedPlugins(configManager);
        const classes = pluginManager.getPluginClasses().filter(({ descriptor }) =>
            !descriptor.hidden && [descriptor.name, descriptor.description, ...(descriptor.tags ?? [])]
                .some(value => value?.toLowerCase().includes(needle)),
        );
        const rowsForSort = classes.map(pluginClass => ({
            pluginClass, name: pluginClass.descriptor.name, pinned: pinned.has(pluginClass.descriptor.name),
        }));
        rowsForSort.sort((a, b) => comparePlugins(a, b, needle));
        const rows = [];
        if ("python_rs client settings".includes(needle)) {
            rows.push(PluginListItem({
                name: "Python_RS",
                description: "Client settings",
                onOpenConfig: () => openConfig("Python_RS", RuneLiteConfig),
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
    const unsubscribePlugins = pluginManager.subscribe(renderList);
    const unsubscribeConfig = configManager.addListener(renderList);
    const unsubscribeRequests = onConfigurationRequest(() => showRequested(takePendingConfiguration()));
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
