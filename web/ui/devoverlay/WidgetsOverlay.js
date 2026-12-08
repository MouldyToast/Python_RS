// Widget overlay lifecycle adapted from TSPS. See web/LICENSE-cache-model-reader.
import { renderWidgetTreeGL } from "../../widgets/gl/widgetsGl/renderWidgetTree.js";
import { COMBAT_OPTIONS_GROUP_ID, COMBAT_OPTIONS_STONE, WELCOME_SCREEN_GROUP_ID } from "../../game/OsrsClient.js";

// Cache 2777 toplevel_osrs_stretch:side_background.
const SIDE_BACKGROUND = (161 << 16) | 38;
const COMBAT_OPTIONS_ICON = (161 << 16) | 66;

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
            delete this.canvas.dataset.mountedGroup;
            delete this.canvas.dataset.activeGroup;
            for (const root of manager.getAllGroupRoots(manager.rootInterface)) renderWidgetTreeGL(this.renderer, root, options);
        } else {
            const mount = [...manager.interfaceParents].find(([, parent]) => parent.group === COMBAT_OPTIONS_GROUP_ID);
            const paths = [];
            const draw = (uid, pointerRegion) => {
                const widget = manager.getWidgetByUid(uid);
                if (!widget || manager.isEffectivelyHidden(uid)) return;
                const origin = manager.getWidgetOffset(widget);
                renderWidgetTreeGL(this.renderer, widget, {...options, origin});
                if (pointerRegion) {
                    const x = origin.x + widget.x, y = origin.y + widget.y;
                    paths.push(`M${x} ${y}h${widget.width}v${widget.height}h-${widget.width}z`);
                }
            };
            if (mount) {
                const active = !manager.isEffectivelyHidden(mount[0]);
                if (active) draw(SIDE_BACKGROUND, true);
                draw(COMBAT_OPTIONS_STONE, true);
                draw(COMBAT_OPTIONS_ICON, false);
                this.canvas.dataset.mountedGroup = String(mount[1].group);
                if (active) {
                    draw(mount[0], false);
                    this.canvas.dataset.activeGroup = String(mount[1].group);
                } else {
                    delete this.canvas.dataset.activeGroup;
                }
            }
            // Keep the unused world area interactive when only the tab button is visible.
            this.canvas.style.clipPath = paths.length ? `path("${paths.join(" ")}")` : "inset(100%)";
        }
        this.hitRects = hitRects;
        this.canvas.dataset.root = String(manager.rootInterface);
    };
}
