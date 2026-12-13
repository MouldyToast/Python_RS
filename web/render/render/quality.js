import { isHandheldDevice } from "../../common/utils/DeviceUtil.js";
import { GameState } from "../../game/login/GameState.js";
import { getPerformancePolicy } from "../../game/performance/PerformancePolicy.js";
import { resolveSceneRenderSize } from "../SceneResolution.js";

const HANDHELD_LOW_CANVAS_SCALE = 2;

export function getCanvasResolutionScale(host, cssWidth, cssHeight) {
    const dpr = globalThis.window?.devicePixelRatio || 1;
    if (!Number.isFinite(dpr) || dpr <= 1) return 1;

    const state = host.osrsClient.stateMachine.getState();
    const login = state <= GameState.CONNECTING || state === GameState.SPECIAL_LOGIN;
    const lowHandheld = isHandheldDevice && getPerformancePolicy().preset === "low";
    const maxScale = !login && lowHandheld ? HANDHELD_LOW_CANVAS_SCALE : 3;
    const targetScale = Math.min(dpr, maxScale);
    const maxPixelCount = isHandheldDevice ? 6_000_000 : 12_000_000;
    const safeWidth = Number.isFinite(cssWidth) ? Math.max(1, cssWidth) : 1;
    const safeHeight = Number.isFinite(cssHeight) ? Math.max(1, cssHeight) : 1;
    return Math.max(1, Math.min(targetScale, Math.sqrt(maxPixelCount / (safeWidth * safeHeight))));
}

export function getSceneResolutionScale(host) {
    const policy = getPerformancePolicy();
    const baseline = Math.max(0.5, Math.min(1, policy.sceneResolution));
    const canvasScale = Math.min(3, globalThis.window?.devicePixelRatio || 1);
    const scale = isHandheldDevice && policy.preset !== "low" && canvasScale > HANDHELD_LOW_CANVAS_SCALE
        ? baseline * HANDHELD_LOW_CANVAS_SCALE / canvasScale
        : baseline;
    host.osrsClient.mobileEffectiveResolutionScale = scale;
    return scale;
}

export function getSceneRenderSize(host, canvas) {
    return resolveSceneRenderSize(canvas.width, canvas.height, getSceneResolutionScale(host));
}
