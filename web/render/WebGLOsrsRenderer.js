import { Renderer } from "../game/render/Renderer.js";
import { getCanvasResolutionScale } from "./render/quality.js";

export class WebGLOsrsRenderer extends Renderer {
    getCanvasResolutionScale(cssWidth, cssHeight) {
        return getCanvasResolutionScale(cssWidth, cssHeight);
    }
}
