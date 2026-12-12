// Keep the last ready scene while the destination square is loading.
export class SceneFrameHold {
    static MAX_HOLD_MS = 10_000;
    holdingSinceMs = -1;

    update(heldFrameValid, squareReady, nowMs) {
        if (squareReady) {
            this.reset();
            return false;
        }
        if (!heldFrameValid) return false;
        if (this.holdingSinceMs < 0) this.holdingSinceMs = nowMs;
        return nowMs - this.holdingSinceMs < SceneFrameHold.MAX_HOLD_MS;
    }

    reset() {
        this.holdingSinceMs = -1;
    }
}
