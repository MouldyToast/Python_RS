// Device options used by the revision-243 All Settings scripts. See TSPS allSettingsClient.
import { PerformanceConfig } from "../performance/PerformanceConfig.js";
import { refreshPerformancePolicy } from "../performance/PerformancePolicy.js";

export const DEVICE_OPTION_FOREGROUND_FPS = 5;
export const DEVICE_OPTION_VIEW_DISTANCE = 14;
export const DEVICE_OPTION_FULLSCREEN = 17;
export const DEVICE_OPTION_AFK_MINUTES = 23;
export const DEVICE_OPTION_BACKGROUND_FPS = 26;
export const DEFAULT_FOREGROUND_FPS = 999;
export const DEFAULT_BACKGROUND_FPS = 30;

const FPS_VALUES = new Set([15, 20, 30, 60, 120, 144, 165, 180, 240, 999]);
const VIEW_DISTANCE_CLICK_SCRIPTS = new Set([439, 3861]);
const STORAGE_KEYS = new Map([
    [DEVICE_OPTION_FOREGROUND_FPS, "osrs.maxForegroundFps"],
    [DEVICE_OPTION_BACKGROUND_FPS, "osrs.maxBackgroundFps"],
    [DEVICE_OPTION_AFK_MINUTES, "osrs.afkMinutes"],
    [DEVICE_OPTION_FULLSCREEN, "osrs.fullscreen"],
]);

export function loadDeviceOption(id) {
    try {
        const value = Number(globalThis.localStorage?.getItem(STORAGE_KEYS.get(id)));
        return Number.isFinite(value) ? value : 0;
    } catch {
        return 0;
    }
}

export function saveDeviceOption(id, value) {
    try {
        globalThis.localStorage?.setItem(STORAGE_KEYS.get(id), String(value));
    } catch {
        // The client retains the current session's choice if storage is blocked.
    }
}

export function foregroundFpsCap(value) {
    const fps = value | 0;
    if (!FPS_VALUES.has(fps)) return null;
    return fps === 999 ? 0 : fps;
}

export function afkLogoutMinutes(value) {
    const minutes = value | 0;
    return [5, 10, 15, 20, 25, 30].includes(minutes) ? minutes : 5;
}

export function viewDistanceChosen(runningScripts) {
    return runningScripts.some(id => VIEW_DISTANCE_CLICK_SCRIPTS.has(id));
}

export function chooseViewDistance(configManager, value) {
    if (value <= 0 || !configManager) return;
    configManager.setConfigValue(PerformanceConfig, "drawDistance", Math.max(25, Math.min(90, value | 0)));
    refreshPerformancePolicy();
}

export function fullscreenChange(value, active) {
    if (value === 1 && !active) return "enter";
    if (value !== 1 && active) return "exit";
    return "stay";
}
