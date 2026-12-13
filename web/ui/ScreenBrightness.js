// Revision-243 settings_set_slider writes device option 6. See TSPS ScreenBrightness.
export const DEVICE_OPTION_SCREEN_BRIGHTNESS = 6;
export const DEFAULT_SCREEN_BRIGHTNESS = 40;
const STORAGE_KEY = "osrs.screenBrightness";

export function normalizeScreenBrightness(value) {
    if (!Number.isFinite(value)) return DEFAULT_SCREEN_BRIGHTNESS;
    return Math.max(0, Math.min(100, Math.round(value)));
}

export function gammaFromScreenBrightness(value) {
    return 1 - normalizeScreenBrightness(value) / 200;
}

export function loadScreenBrightness() {
    try {
        const value = globalThis.localStorage?.getItem(STORAGE_KEY);
        return value == null ? DEFAULT_SCREEN_BRIGHTNESS : normalizeScreenBrightness(Number(value));
    } catch {
        return DEFAULT_SCREEN_BRIGHTNESS;
    }
}

export function saveScreenBrightness(value) {
    try {
        globalThis.localStorage?.setItem(STORAGE_KEY, String(normalizeScreenBrightness(value)));
    } catch {
        // Keep the active slider value even when storage is blocked.
    }
}

// Debounce map workers while dragging the slider, as in TSPS.
export class WorkerPaletteSync {
    constructor(send, redraw, delayMs = 250) {
        this.send = send;
        this.redraw = redraw;
        this.delayMs = delayMs;
    }

    seed(gamma) {
        clearTimeout(this.timer);
        this.sent = gamma;
        this.generation = (this.generation ?? 0) + 1;
    }

    request(gamma) {
        clearTimeout(this.timer);
        if (gamma === this.sent) return;
        this.timer = setTimeout(() => {
            this.seed(gamma);
            const generation = this.generation;
            void this.send(gamma).then(() => {
                if (generation === this.generation) this.redraw();
            }, () => {});
        }, this.delayMs);
    }
}
