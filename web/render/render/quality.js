import { isHandheldDevice } from "../../common/utils/DeviceUtil.js";

export function getCanvasResolutionScale(cssWidth, cssHeight) {
    const dpr = window.devicePixelRatio || 1;
    if (!Number.isFinite(dpr) || dpr <= 1) return 1;

    const targetScale = Math.min(dpr, isHandheldDevice ? 2 : 3);
    const maxPixelCount = isHandheldDevice ? 6_000_000 : 12_000_000;
    const cssPixelCount = Math.max(1, cssWidth) * Math.max(1, cssHeight);
    return Math.max(1, Math.min(targetScale, Math.sqrt(maxPixelCount / cssPixelCount)));
}
