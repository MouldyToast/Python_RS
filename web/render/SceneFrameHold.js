// Keep the last ready scene while the destination square is loading.
export class SceneFrameHold {
    static MAX_HOLD_MS = 10_000;
    holdingSinceMs = -1;

    held = false;

    get isHolding() {
        return this.held;
    }

    update(heldFrameValid, squareReady, nowMs) {
        this.held = this.shouldHold(heldFrameValid, squareReady, nowMs);
        return this.held;
    }

    shouldHold(heldFrameValid, squareReady, nowMs) {
        if (squareReady) {
            this.reset();
            return false;
        }
        if (!heldFrameValid) return false;
        if (this.holdingSinceMs < 0) this.holdingSinceMs = nowMs;
        return nowMs - this.holdingSinceMs < SceneFrameHold.MAX_HOLD_MS;
    }

    reset() {
        this.held = false;
        this.holdingSinceMs = -1;
    }
}
