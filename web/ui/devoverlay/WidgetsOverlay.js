// Widget overlay lifecycle adapted from TSPS. See web/LICENSE-cache-model-reader.
import { renderWidgetTreeGL } from "../../widgets/gl/widgetsGl/renderWidgetTree.js";

export class WidgetsOverlay {
    constructor(canvas, renderer, textures, models, client) {
        this.canvas = canvas;
        this.renderer = renderer;
        this.textures = textures;
        this.models = models;
        this.client = client;
        this.hitRects = [];
    }

    setVisible(visible) {
        this.canvas.hidden = !visible;
        if (visible) {
            this.canvas.focus();
            this.requestRender();
        } else {
            cancelAnimationFrame(this.frame);
            this.frame = undefined;
            this.hitRects = [];
        }
    }

    requestRender = () => {
        if (!this.canvas.hidden && this.frame === undefined) this.frame = requestAnimationFrame(this.draw);
    };

    draw = () => {
        this.frame = undefined;
        const manager = this.client.widgetManager;
        if (!manager?.root || this.canvas.hidden) return;
        const width = this.canvas.clientWidth, height = this.canvas.clientHeight;
        if (!width || !height) return;
        const scale = window.devicePixelRatio || 1;
        const bufferWidth = Math.round(width * scale), bufferHeight = Math.round(height * scale);
        if (this.canvas.width !== bufferWidth) this.canvas.width = bufferWidth;
        if (this.canvas.height !== bufferHeight) this.canvas.height = bufferHeight;
        manager.ensureLayout();
        this.renderer.begin(width, height);
        const hitRects = [];
        const options = {manager, textures: this.textures, models: this.models, hitRects,
            objTypeLoader: this.client.cs2Types?.objTypeLoader, clip: {x0: 0, y0: 0, x1: width, y1: height}};
        for (const root of manager.getAllGroupRoots(manager.rootInterface)) renderWidgetTreeGL(this.renderer, root, options);
        this.hitRects = hitRects;
        this.canvas.dataset.root = String(manager.rootInterface);
    };
}
