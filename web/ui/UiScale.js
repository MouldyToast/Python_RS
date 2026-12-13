// Native interface scaling and desktop layout limits follow TSPS UiScale and render/quality.
const SCALE_STORAGE_KEY = "osrs.runeliteUiScale";
const MOBILE_SCALE_STORAGE_KEY = "osrs.runeliteUiScale.mobile";
export const OSRS_INTERFACE_SCALING_MIN_DESKTOP_PERCENT = 100;
export const OSRS_INTERFACE_SCALING_MIN_MOBILE_PERCENT = 175;
export const OSRS_INTERFACE_SCALING_MAX_PERCENT = 400;
export const DEVICE_OPTION_INTERFACE_SCALING = 27;

export function getDefaultInterfaceScalingPercent(mobile = false) {
    return mobile ? 400 : 100;
}

export function normalizeOsrsInterfaceScalingPercent(value, mobile = false) {
    const min = mobile ? OSRS_INTERFACE_SCALING_MIN_MOBILE_PERCENT : OSRS_INTERFACE_SCALING_MIN_DESKTOP_PERCENT;
    return Number.isFinite(value) ? Math.round(Math.max(min, Math.min(OSRS_INTERFACE_SCALING_MAX_PERCENT, value))) : min;
}

const percentages = new Map();
export function getOsrsInterfaceScalingPercent(mobile = false) {
    if (!percentages.has(mobile)) {
        let percent = getDefaultInterfaceScalingPercent(mobile);
        try {
            const stored = globalThis.localStorage?.getItem(mobile ? MOBILE_SCALE_STORAGE_KEY : SCALE_STORAGE_KEY);
            if (stored != null && Number.isFinite(Number(stored))) {
                percent = normalizeOsrsInterfaceScalingPercent(Number(stored) * (mobile ? 1 : 100), mobile);
            }
        } catch {}
        percentages.set(mobile, percent);
    }
    return percentages.get(mobile);
}

export function setOsrsInterfaceScalingPercent(value, mobile = false) {
    const percent = normalizeOsrsInterfaceScalingPercent(value, mobile);
    percentages.set(mobile, percent);
    try {
        const key = mobile ? MOBILE_SCALE_STORAGE_KEY : SCALE_STORAGE_KEY;
        if (percent === getDefaultInterfaceScalingPercent(mobile)) globalThis.localStorage?.removeItem(key);
        else globalThis.localStorage?.setItem(key, String(percent / (mobile ? 1 : 100)));
    } catch {}
}

export function getUiRenderMetrics(cssWidth, cssHeight, dpr, resizable) {
    const bufferWidth = Math.round(cssWidth * dpr), bufferHeight = Math.round(cssHeight * dpr);
    const ratio = bufferWidth / Math.max(1, cssWidth);
    const rounded = Math.max(1, Math.round(ratio));
    const snappedDpr = bufferWidth / rounded >= 765 && bufferHeight / rounded >= 503
        ? rounded : Math.max(1, Math.floor(ratio));
    const width = bufferWidth / snappedDpr, height = bufferHeight / snappedDpr;
    const requested = resizable ? getOsrsInterfaceScalingPercent() / 100 : 1;
    const scale = Math.min(requested, Math.max(1, Math.min(width / 765, height / 503)));
    return {
        width: Math.ceil(width / scale), height: Math.ceil(height / scale),
        bufferWidth, bufferHeight, cssScale: snappedDpr * scale / dpr,
        renderScale: snappedDpr * scale,
    };
}

export function widgetPoint(canvas, event, cssScale = 1) {
    const {left, top} = canvas.getBoundingClientRect();
    return [(event.clientX - left) / cssScale, (event.clientY - top) / cssScale];
}
