// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
import { ConfigChanged } from "../../api/events/index.js";
import { isConfigGroupDescriptor } from "./ConfigItem.js";
import { defaultConfigStorage } from "./ConfigStorage.js";
import { FontType } from "./FontType.js";
import { Keybind } from "./Keybind.js";
export const CONFIG_PREFIX = "rl.config.";
function keyPath(group, key) {
    return `${CONFIG_PREFIX}${group}.${key}`;
}
function itemKey(item, property) {
    return item.keyName ?? property;
}
export function serializeConfigValue(item, value) {
    if (value === undefined || value === null) return "";
    if (item.keybind) return String(value instanceof Keybind ? value : Keybind.parse(String(value)));
    if (item.fontType) {
        const fallback = item.default instanceof FontType ? item.default : FontType.REGULAR;
        return String(value instanceof FontType ? value : FontType.parse(String(value), fallback));
    }
    if (item.color) {
        const color = Math.max(0, Math.floor(Number(value))) >>> 0;
        const hasAlpha = item.alpha && (color & 0xff000000) !== 0;
        const hex = (color >>> 0).toString(16).padStart(8, "0");
        return hasAlpha ? `#${hex}` : `#${hex.slice(2)}`;
    }
    if (item.enum) {
        for (const [name, enumValue] of Object.entries(item.enum)) {
            if (enumValue === value) return name;
        }
        return String(value);
    }
    return String(value);
}
export function parseConfigValue(item, raw) {
    if (raw === null || raw === undefined) return item.default;
    if (raw === "") return typeof item.default === "string" && !item.enum && !item.keybind ? "" : item.default;
    if (item.keybind) return Keybind.parse(raw, item.default instanceof Keybind ? item.default : Keybind.NOT_SET);
    if (item.fontType) return FontType.parse(raw, item.default instanceof FontType ? item.default : FontType.REGULAR);
    if (item.color) {
        if (raw.startsWith("#")) {
            const hex = raw.slice(1);
            return parseInt(hex, 16) >>> 0;
        }
        const numeric = Number(raw);
        return Number.isFinite(numeric) ? numeric >>> 0 : item.default;
    }
    if (item.enum) {
        if (Object.prototype.hasOwnProperty.call(item.enum, raw)) {
            return item.enum[raw];
        }
        const numeric = Number(raw);
        return Number.isFinite(numeric) ? numeric : raw;
    }
    switch(typeof item.default) {
        case "boolean":
            return raw === "true";
        case "number":
            {
                const numeric = Number(raw);
                return Number.isFinite(numeric) ? numeric : item.default;
            }
        default:
            return raw;
    }
}
export class ConfigManager {
    events;
    storage;
    descriptors = new Map();
    accessors = new Map();
    listeners = new Set();
    storageEventHandler;
    constructor(events, storage = defaultConfigStorage()) {
        this.events = events;
        this.storage = storage;
        if (typeof window !== "undefined" && typeof window.addEventListener === "function") {
            this.storageEventHandler = (event) => {
                if (!event.key || !event.key.startsWith(CONFIG_PREFIX)) return;
                const [group, ...rest] = event.key.slice(CONFIG_PREFIX.length).split(".");
                this.emit(new ConfigChanged(group, rest.join("."), event.oldValue ?? undefined, event.newValue ?? undefined));
            };
            window.addEventListener("storage", this.storageEventHandler);
        }
    }
    registerConfig(descriptor) {
        this.descriptors.set(descriptor.group, descriptor);
    }
    getConfigDescriptor(group) {
        return this.descriptors.get(group);
    }
    getConfigDescriptors() {
        return [
            ...this.descriptors.values()
        ];
    }
    getConfig(descriptor) {
        this.registerConfig(descriptor);
        const cached = this.accessors.get(descriptor);
        if (cached) return cached;
        const accessor = {};
        for (const [property, item] of Object.entries(descriptor.items)) {
            accessor[property] = () => parseConfigValue(item, this.getConfiguration(descriptor.group, itemKey(item, property)));
        }
        const config = accessor;
        this.accessors.set(descriptor, config);
        return config;
    }
    getConfiguration(group, key) {
        const raw = this.storage.getItem(keyPath(group, key));
        return raw === null ? undefined : raw;
    }
    setConfiguration(group, key, value) {
        const previous = this.getConfiguration(group, key);
        if (previous === undefined && value === undefined) return;
        const serialized = String(value);
        if (previous === serialized) return;
        this.storage.setItem(keyPath(group, key), serialized);
        this.emit(new ConfigChanged(group, key, previous, serialized));
    }
    setConfigValue(descriptor, property, value) {
        const item = descriptor.items[property];
        if (!item) return;
        this.setConfiguration(descriptor.group, item.keyName ?? property, serializeConfigValue(item, value));
    }
    setDefaultConfiguration(descriptor, override) {
        if (!override) return;
        for (const [property, item] of Object.entries(descriptor.items)) {
            this.unsetConfiguration(descriptor.group, itemKey(item, property));
        }
    }
    unsetConfiguration(group, key) {
        const previous = this.getConfiguration(group, key);
        if (previous === undefined) return;
        this.storage.removeItem(keyPath(group, key));
        this.emit(new ConfigChanged(group, key, previous, undefined));
    }
    getConfigurationKeys(prefix) {
        const keys = [];
        for(let i = 0; i < this.storage.length; i++) {
            const key = this.storage.key(i);
            if (key?.startsWith(CONFIG_PREFIX + prefix)) keys.push(key.slice(CONFIG_PREFIX.length));
        }
        return keys;
    }
    isMigrated(name) {
        return this.storage.getItem(`${CONFIG_PREFIX}migrated.${name}`) === "true";
    }
    markMigrated(name) {
        this.storage.setItem(`${CONFIG_PREFIX}migrated.${name}`, "true");
    }
    readStorageItem(key) {
        return this.storage.getItem(key);
    }
    addListener(listener) {
        this.listeners.add(listener);
        return () => this.listeners.delete(listener);
    }
    destroy() {
        if (this.storageEventHandler && typeof window !== "undefined") {
            window.removeEventListener("storage", this.storageEventHandler);
        }
        this.listeners.clear();
    }
    emit(event) {
        for (const listener of this.listeners)listener(event);
        this.events?.post(event);
    }
}
export { isConfigGroupDescriptor };
