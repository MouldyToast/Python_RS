// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
import { Renderer } from "./render/Renderer.js";
import { getPerformancePolicy } from "./performance/PerformancePolicy.js";

export class GameRenderer extends Renderer {
    constructor(osrsClient) {
        super();
        this.osrsClient = osrsClient;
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
