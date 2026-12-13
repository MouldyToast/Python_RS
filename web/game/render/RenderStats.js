// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
export class RenderStats {
    frameTimeFps = 0;
    frameCount = 0;
    fpsFrameCount = 0;
    fpsAccumulatedTime = 0;

    update(time) {
        this.fpsLastUpdate ??= time;
        if (this.lastFrameTime !== undefined) {
            this.fpsFrameCount++;
            this.fpsAccumulatedTime += time - this.lastFrameTime;
        }
        this.lastFrameTime = time;
        this.frameCount++;
        if (time - this.fpsLastUpdate < 1000) return;
        this.frameTimeFps = this.fpsFrameCount * 1000 / this.fpsAccumulatedTime;
        this.fpsFrameCount = 0;
        this.fpsAccumulatedTime = 0;
        this.fpsLastUpdate = time;
    }
}
