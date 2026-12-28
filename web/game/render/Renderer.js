// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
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

    // TSPS client/game/render/Renderer.ts (c6c2bfa7b30303bcf6bfc2d7c6b41ed21d40fca4).
    // Scene uploads and input can also request a frame. Keep a single pending callback.
    createFrameScheduler(render) {
        let frame;
        let timer;
        let nextFrameTime;
        let pacingLimit;
        let stopped = false;
        const page = globalThis.document;
        let hidden;

        const scheduleNext = () => {
            if (stopped || frame !== undefined || timer !== undefined) return;
            if (hidden) {
                const limit = this.getEffectiveFpsLimit();
                timer = setTimeout(() => onFrame(performance.now()), limit > 0 ? 1000 / limit : 16);
            } else {
                frame = requestAnimationFrame(onFrame);
            }
        };

        const cancel = () => {
            if (frame !== undefined) cancelAnimationFrame(frame);
            if (timer !== undefined) clearTimeout(timer);
            frame = timer = undefined;
        };

        const visibilityChanged = () => {
            if (hidden === page.hidden) return;
            hidden = page.hidden;
            cancel();
            scheduleNext();
        };

        const onFrame = time => {
            frame = timer = undefined;
            if (stopped) return;
            try {
                const limit = this.getEffectiveFpsLimit();
                const sample = globalThis.sceneProbe?.callback(this, time, limit);
                if (hidden) {
                    // The background timer already enforces the effective limit.
                    nextFrameTime = undefined;
                } else if (limit > 0) {
                    if (pacingLimit !== limit) {
                        pacingLimit = limit;
                        nextFrameTime = undefined;
                    }
                    const budget = 1000 / limit;
                    const tolerance = Math.min(2, budget * 0.1);
                    const due = nextFrameTime;
                    const last = this.stats.lastFrameTime;
                    if (due !== undefined && last !== undefined &&
                        time - last < budget - tolerance && time + tolerance < due) {
                        globalThis.sceneProbe?.frame(sample, time);
                        return;
                    }
                    // Follow fixed deadlines across uneven refreshes, discarding debt after a stall.
                    let next = (due ?? time) + budget;
                    if (next > time + budget || next <= time - budget) next = time + budget;
                    nextFrameTime = next;
                } else {
                    nextFrameTime = undefined;
                    pacingLimit = limit;
                }

                this.stats.update(time);
                const start = globalThis.sceneProbe && performance.now();
                render(time);
                globalThis.sceneProbe?.frame(sample, time, start, this.stats.frameTimeFps);
            } finally {
                scheduleNext();
            }
        };

        return {
            schedule() {
                if (stopped || hidden !== undefined) return;
                hidden = !!page?.hidden;
                page?.addEventListener("visibilitychange", visibilityChanged);
                scheduleNext();
            },
            dispose() {
                stopped = true;
                page?.removeEventListener("visibilitychange", visibilityChanged);
                cancel();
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
