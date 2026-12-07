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
