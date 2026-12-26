import { RenderStats } from "./RenderStats.js";
import { getCanvasCssSize } from "../../common/utils/DeviceUtil.js";

function resizeCanvas(renderer) {
    const { canvas } = renderer;
    const { width: cssWidth, height: cssHeight } = getCanvasCssSize(canvas);
    const scale = renderer.getCanvasResolutionScale(cssWidth, cssHeight);
    const width = Math.max(1, Math.round(cssWidth * scale));
    const height = Math.max(1, Math.round(cssHeight * scale));
    if (canvas.width === width && canvas.height === height) return;

    canvas.width = width;
    canvas.height = height;
    for (const listener of renderer.canvasResizeListeners) listener();
}

export class Renderer {
    canvasResizeListeners = new Set();
    stats = new RenderStats();

    getEffectiveFpsLimit() {
        return Math.max(0, this.fpsLimit | 0);
    }

    createFrameScheduler(render) {
        let frame;
        let idleTimer;
        let lastCallback;
        let previousLimit;
        let framePacingDebtMs = 0;
        let stopped = false;

        const schedule = () => {
            clearTimeout(idleTimer);
            if (!stopped && frame === undefined) frame = requestAnimationFrame(onFrame);
        };

        const onFrame = time => {
            frame = undefined;
            const limit = this.getEffectiveFpsLimit();
            const delta = time - (lastCallback ?? time);
            const sample = globalThis.sceneProbe?.callback(this, time, limit);
            lastCallback = time;
            if (limit !== previousLimit) {
                framePacingDebtMs = 0;
                previousLimit = limit;
            } else if (limit > 0) {
                const budget = 1000 / limit;
                framePacingDebtMs = Math.min(budget * 2, framePacingDebtMs + delta);
                if (framePacingDebtMs < budget) {
                    globalThis.sceneProbe?.frame(sample, time);
                    schedule();
                    return;
                }
                framePacingDebtMs -= budget;
            }

            this.stats.update(time);
            const start = globalThis.sceneProbe && performance.now();
            const next = render(time);
            globalThis.sceneProbe?.frame(sample, time, start, next, this.stats.frameTimeFps);
            if (frame !== undefined || stopped || !Number.isFinite(next)) return;
            if (next <= time) schedule();
            else idleTimer = setTimeout(schedule, Math.max(0, next - performance.now()));
        };

        return {
            schedule,
            dispose() {
                stopped = true;
                clearTimeout(idleTimer);
                if (frame !== undefined) cancelAnimationFrame(frame);
            },
        };
    }

    constructor() {
        this.canvas = document.createElement("canvas");
        this.canvas.style.width = "100%";
        this.canvas.style.height = "100%";
        this.canvas.tabIndex = 0;
    }

    getCanvasResolutionScale() {
        return 1;
    }

    forceResize = () => resizeCanvas(this);

    attachResizeObserver() {
        if (this.resizeObserver || typeof ResizeObserver === "undefined") return;
        this.resizeObserver = new ResizeObserver(this.forceResize);
        this.resizeObserver.observe(this.canvas);
    }
}
