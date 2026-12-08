import { SceneRaycaster } from "../game/scene/SceneRaycaster.js";
import { checkInteractions } from "./render/interact/check.js";
import { screenToRay } from "./render/interact/menu2.js";
import { Renderer } from "../game/render/Renderer.js";
import { getCanvasResolutionScale } from "./render/quality.js";

export class WebGLOsrsRenderer extends Renderer {
    setMapManager(mapManager, scheduleDraw) {
        this.mapManager = mapManager;
        this.sceneRaycaster = mapManager && new SceneRaycaster(mapManager);
        this.scheduleInteractionFrame = scheduleDraw;
        this.interactionView = undefined;
        this.interactionClick = undefined;
    }

    queueInteractionClick(event, client, socket) {
        if (!this.scheduleInteractionFrame) return;
        const {clientX, clientY, ctrlKey} = event;
        this.interactionClick = {clientX, clientY, ctrlKey, client, socket,
            selectedItem: client.clientState.selectedItem};
        this.scheduleInteractionFrame();
    }

    screenToRay(mouseX, mouseY) {
        return screenToRay(this, mouseX, mouseY);
    }

    getPlayerRawPlane() {
        return this.interactionView?.rawPlane | 0;
    }

    checkInteractions() {
        checkInteractions(this);
    }

    getCanvasResolutionScale(cssWidth, cssHeight) {
        return getCanvasResolutionScale(cssWidth, cssHeight);
    }
}
