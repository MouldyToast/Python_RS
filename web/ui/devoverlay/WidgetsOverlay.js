// Widget overlay lifecycle adapted from TSPS. See web/LICENSE-cache-model-reader.
import { renderWidgetTreeGL } from "../../widgets/gl/widgetsGl/renderWidgetTree.js";
import { COMBAT_OPTIONS_GROUP_ID, WELCOME_SCREEN_GROUP_ID } from "../../game/OsrsClient.js";

// Cache 2777 toplevel_osrs_stretch:side_background.
const SIDE_BACKGROUND = (161 << 16) | 38;

export class WidgetsOverlay {
    constructor(canvas, renderer, textures, models, client) {
        this.canvas = canvas;
        this.renderer = renderer;
        this.textures = textures;
        this.models = models;
        this.client = client;
        this.hitRects = [];
    }

    setVisible(visible, focus = false) {
        this.canvas.hidden = !visible;
        if (visible) {
            if (focus) this.canvas.focus();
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
        if (manager.rootInterface === WELCOME_SCREEN_GROUP_ID) {
            this.canvas.style.clipPath = "";
            for (const root of manager.getAllGroupRoots(manager.rootInterface)) renderWidgetTreeGL(this.renderer, root, options);
        } else {
            const mount = [...manager.interfaceParents].find(([, parent]) => parent.group === COMBAT_OPTIONS_GROUP_ID);
            const background = manager.getWidgetByUid(SIDE_BACKGROUND);
            if (!mount || !background) return;
            const panel = manager.getWidgetByUid(mount[0]);
            const origin = manager.getWidgetOffset(background);
            const x = origin.x + background.x, y = origin.y + background.y;
            this.canvas.style.clipPath = `inset(${y}px ${width - x - background.width}px ${height - y - background.height}px ${x}px)`;
            renderWidgetTreeGL(this.renderer, background, {...options, origin});
            renderWidgetTreeGL(this.renderer, panel, {...options, origin: manager.getWidgetOffset(panel)});
            this.canvas.dataset.mountedGroup = String(mount[1].group);
        }
        this.hitRects = hitRects;
        this.canvas.dataset.root = String(manager.rootInterface);
    };
}
