// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
let pending;
const listeners = new Set();
export function openConfiguration(pluginClass) {
    if (listeners.size === 0) return;
    pending = pluginClass;
    for (const listener of listeners)listener(pluginClass);
}
export function onConfigurationRequest(listener) {
    listeners.add(listener);
    return () => {
        listeners.delete(listener);
        if (listeners.size === 0) pending = undefined;
    };
}
export function takePendingConfiguration() {
    const request = pending;
    pending = undefined;
    return request;
}
