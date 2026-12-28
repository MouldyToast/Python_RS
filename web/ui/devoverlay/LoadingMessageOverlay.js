// In-game scene loads, adapted from TSPS. See web/runelite/LICENSE-TSPS.
import { GameState } from "../../game/login/GameState.js";

export class LoadingMessageOverlay {
    sceneLoadingSince = -1;
    sceneLoading = false;
    sceneLoadingDelay = 150;

    update(time, state, mapManager) {
        const loading = state === GameState.LOGGED_IN && mapManager && !mapManager.isViewSquareReady();
        if (!loading) this.sceneLoadingSince = -1;
        else if (this.sceneLoadingSince < 0) this.sceneLoadingSince = time;
        const visible = this.sceneLoadingSince >= 0 && time - this.sceneLoadingSince >= this.sceneLoadingDelay;
        const changed = this.sceneLoading !== visible;
        this.sceneLoading = visible;
        return changed;
    }

    draw(renderer) {
        if (!this.sceneLoading) return;
        if (!this.texture) {
            const message = "Loading - please wait.";
            const canvas = document.createElement("canvas");
            const ctx = canvas.getContext("2d", {alpha: false});
            ctx.font = "12px Arial, sans-serif";
            canvas.width = this.width = Math.ceil(ctx.measureText(message).width) + 12;
            canvas.height = 23;
            ctx.fillStyle = "#000";
            ctx.fillRect(0, 0, canvas.width, canvas.height);
            ctx.strokeStyle = ctx.fillStyle = "#fff";
            ctx.strokeRect(0.5, 0.5, canvas.width - 1, canvas.height - 1);
            ctx.font = "12px Arial, sans-serif";
            ctx.textBaseline = "top";
            ctx.fillText(message, 6, 5);
            this.texture = renderer.texture(canvas);
        }
        renderer.drawQuad(this.texture, 10, 10, this.width, 23);
    }
}
