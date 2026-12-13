// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
import { Renderer } from "./render/Renderer.js";
import { getPerformancePolicy } from "./performance/PerformancePolicy.js";

export class GameRenderer extends Renderer {
    constructor(osrsClient) {
        super();
        this.osrsClient = osrsClient;
        this.playerRenderState = {fraction: 1};
    }

    minimapSources = new WeakMap();
    minimapRequests = new WeakMap();

    registerMinimapSource(square, input) {
        this.minimapSources.set(square, input);
    }

    async requestMinimapImage(square, level) {
        if (!Number.isInteger(level) || level < 0 || level >= 4) return;
        const source = this.minimapSources.get(square);
        const manager = this.mapManager;
        if (!source || !manager || manager.terrain.get(source.key) !== square) return;
        let requests = this.minimapRequests.get(square);
        if (!requests) this.minimapRequests.set(square, requests = new Map());
        if ((requests.get(level) ?? 0) > Date.now()) return;
        requests.set(level, Infinity);
        const isCurrent = () => !manager.signal.aborted && this.mapManager === manager &&
            manager.terrain.get(source.key) === square;
        try {
            const blob = await this.osrsClient.workerPool.queueMinimap(source.input, level, manager.signal);
            if (!isCurrent()) return;
            if (blob) {
                (square.minimapBlobs ??= [])[level] = blob;
                this.osrsClient.onMinimapRender?.(true);
                return;
            }
        } catch (error) {
            if (!isCurrent() || error.name === "AbortError") return;
            console.warn("Could not load minimap floor", level, error);
        } finally {
            requests.set(level, Date.now() + 1000);
        }
        setTimeout(() => {
            if (isCurrent() && this.osrsClient.renderer?.minimapView?.level === level) {
                this.osrsClient.onMinimapRender?.(true);
            }
        }, 1000);
    }

    onRenderStart(now) {
        const lastCycle = this.osrsClient.playerClientTickAt;
        this.playerRenderState.fraction = lastCycle === undefined ? 1 :
            Math.min(1, Math.max(0, (now - lastCycle) / 20));
    }

    onRenderEnd() {
        this.playerRenderState.fraction = 1;
    }

    getEffectiveFpsLimit() {
        let limit = getPerformancePolicy().fpsLimit ?? super.getEffectiveFpsLimit();
        const target = Number(this.osrsClient.targetFps) | 0;
        if (target > 0) limit = limit > 0 ? Math.min(limit, target) : target;
        if (globalThis.document?.hidden) {
            const background = this.osrsClient.backgroundFpsLimit ?? 30;
            if (background > 0) limit = limit > 0 ? Math.min(limit, background) : background;
        }
        return limit > 0 ? limit : 0;
    }
}
