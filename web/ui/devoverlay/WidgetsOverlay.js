// Widget overlay lifecycle adapted from TSPS. See web/LICENSE-cache-model-reader.
import { renderWidgetTreeGL } from "../../widgets/gl/widgetsGl/renderWidgetTree.js";
import { CHATBOX_GROUP_ID, CHATBOX_INPUT_UID, CHATBOX_PANE, PM_CHAT_PANE } from "../../widgets/gl/chatbox.js";
import { drawWidgetMenu } from "../../widgets/gl/choose-option.js";
import { COMBAT_OPTIONS_PANE, COMBAT_OPTIONS_STONE, INVENTORY_PANE, INVENTORY_STONE, MOUSEOVER_COMPONENT, WELCOME_SCREEN_GROUP_ID } from "../../game/OsrsClient.js";

// Cache 2777 toplevel_osrs_stretch:side_background.
const SIDE_BACKGROUND = (161 << 16) | 38;
const COMBAT_OPTIONS_ICON = (161 << 16) | 66;
const INVENTORY_ICON = (161 << 16) | 69;
const SIDE_TABS = [
    [COMBAT_OPTIONS_PANE, COMBAT_OPTIONS_STONE, COMBAT_OPTIONS_ICON],
    [INVENTORY_PANE, INVENTORY_STONE, INVENTORY_ICON],
];

export class WidgetsOverlay {
    constructor(canvas, renderCanvas, renderer, textures, models, client) {
        this.canvas = canvas;
        this.renderCanvas = renderCanvas;
        this.renderer = renderer;
        this.textures = textures;
        this.models = models;
        this.client = client;
        this.hitRects = [];
    }

    setVisible(visible, focus = false) {
        this.canvas.hidden = this.renderCanvas.hidden = !visible;
        if (visible) {
            if (focus) this.canvas.focus();
            this.requestRender();
        } else {
            this.menu = undefined;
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
        if (this.renderCanvas.width !== bufferWidth) this.renderCanvas.width = bufferWidth;
        if (this.renderCanvas.height !== bufferHeight) this.renderCanvas.height = bufferHeight;
        manager.ensureLayout();
        this.renderer.begin(width, height);
        const hitRects = [];
        const options = {manager, textures: this.textures, models: this.models, hitRects,
            objTypeLoader: this.client.cs2Types?.objTypeLoader, selectedItem: this.client.clientState.selectedItem,
            clip: {x0: 0, y0: 0, x1: width, y1: height}};
        if (manager.rootInterface === WELCOME_SCREEN_GROUP_ID) {
            this.menu = undefined;
            this.canvas.style.clipPath = "";
            delete this.canvas.dataset.mountedGroup;
            delete this.canvas.dataset.activeGroup;
            for (const root of manager.getAllGroupRoots(manager.rootInterface)) renderWidgetTreeGL(this.renderer, root, options);
        } else {

            const paths = [];
            const draw = (uid, pointerRegion) => {
                const widget = manager.getWidgetByUid(uid);
                if (!widget || manager.isEffectivelyHidden(uid)) return;
                const origin = manager.getWidgetOffset(widget);
                const drag = manager.interfaceParents.get(uid)?.group === this.drag?.widget.groupId && this.drag &&
                    manager.getWidgetByUid(this.drag.widget.uid) === this.drag.widget &&
                    !manager.isEffectivelyHidden(this.drag.widget.uid) ? this.drag : undefined;
                renderWidgetTreeGL(this.renderer, widget, {...options, origin, drag});
                if (pointerRegion) {
                    const x = origin.x + widget.x, y = origin.y + widget.y;
                    paths.push(`M${x} ${y}h${widget.width}v${widget.height}h-${widget.width}z`);
                }
            };
            const tabs = SIDE_TABS.filter(([pane]) => manager.interfaceParents.has(pane));
            if (manager.interfaceParents.has(INVENTORY_PANE)) this.textures.getFont(496);
            const active = tabs.find(([pane]) => !manager.isEffectivelyHidden(pane));
            delete this.canvas.dataset.activeGroup;
            delete this.canvas.dataset.mountedGroup;
            if (tabs.length) {
                const [pane] = active ?? tabs[0];
                const group = String(manager.interfaceParents.get(pane).group);
                this.canvas.dataset.mountedGroup = group;
                if (active) draw(SIDE_BACKGROUND, true);
                for (const [, stone, icon] of tabs) {
                    draw(stone, true);
                    draw(icon, false);
                }
                if (active) {
                    draw(pane, false);
                    this.canvas.dataset.activeGroup = group;
                }
            }
            draw(CHATBOX_PANE, false);
            draw(PM_CHAT_PANE, false);
            for (const {widget, x0, y0, x1, y1} of hitRects) {
                // TSPS only lets the transparent message area pass clicks through to the world.
                if (widget.groupId === CHATBOX_GROUP_ID &&
                    (widget.noClickThrough || widget.isScrollBar || widget.uid === CHATBOX_INPUT_UID)) {
                    const w = x1 - x0, h = y1 - y0;
                    paths.push(`M${x0} ${y0}h${w}v${h}h-${w}z`);
                }
            }
            if (this.client.widgetPointer && !this.menu) draw(MOUSEOVER_COMPONENT, false);
            if (this.menu) {
                const {widget, itemId, x, y, width, height} = this.menu;
                if (widget && (manager.getWidgetByUid(widget.uid) !== widget || manager.isEffectivelyHidden(widget.uid) ||
                    widget.itemId !== itemId)) this.menu = undefined;
                else {
                    paths.push(`M${x} ${y}h${width}v${height}h-${width}z`);
                    if (this.menu.submenu) {
                        const sub = this.menu.submenu;
                        paths.push(`M${sub.x} ${sub.y}h${sub.width}v${sub.height}h-${sub.width}z`);
                    }
                    this.renderer.clip(options.clip);
                    drawWidgetMenu(this.renderer, this.textures, this.menu);
                }
            }
            // Restrict pointer capture to widget regions while the render canvas draws the full interface.
            this.canvas.style.clipPath = paths.length ? `path("${paths.join(" ")}")` : "inset(100%)";
        }
        this.hitRects = hitRects;
        this.canvas.dataset.root = String(manager.rootInterface);
    };
}
