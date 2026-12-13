// Widget overlay lifecycle adapted from TSPS. See web/LICENSE-cache-model-reader.
import { getPerformancePolicy } from "../../game/performance/PerformancePolicy.js";
import { MinimapRenderer } from "../../widgets/gl/MinimapRenderer.js";
import { renderWidgetTreeGL } from "../../widgets/gl/widgetsGl/renderWidgetTree.js";
import { CHATBOX_GROUP_ID, CHATBOX_INPUT_UID, CHATBOX_PANE, PM_CHAT_PANE } from "../../widgets/gl/chatbox.js";
import { drawWidgetMenu } from "../../widgets/gl/choose-option.js";
import { MOUSEOVER_COMPONENT, SIDE_MENU_UID, WELCOME_SCREEN_GROUP_ID } from "../../game/OsrsClient.js";

import { WORLD_MAP_GROUP_ID, WORLD_MAP_TARGET_UID } from "../../game/worldMap/WorldMapController.js";

const MAP_CONTAINER = (161 << 16) | 95;
const SIDE_PANELS = (161 << 16) | 75;

export class WidgetsOverlay {
    constructor(canvas, renderCanvas, renderer, textures, models, client) {
        this.canvas = canvas;
        this.renderCanvas = renderCanvas;
        this.renderer = renderer;
        this.textures = textures;
        this.models = models;
        this.client = client;
        this.minimap = new MinimapRenderer(renderer, textures, this.requestRender);
        this.hitRects = [];
    }

    setVisible(visible, focus = false) {
        this.canvas.hidden = !visible;
        if (visible) {
            if (this.presentedRoot !== this.client.widgetManager?.root) {
                this.renderCanvas.hidden = true;
                this.hitRects = [];
            }
            if (focus) this.canvas.focus();
            this.requestRender();
        } else {
            this.renderCanvas.hidden = true;
            this.presentedRoot = undefined;
            this.menu = undefined;
            this.minimap.reset();
            cancelAnimationFrame(this.frame);
            clearTimeout(this.drawTimer);
            this.frame = undefined;
            this.hitRects = [];
        }
    }

    requestRender = () => {
        clearTimeout(this.drawTimer);
        if (!this.canvas.hidden && this.frame === undefined) this.frame = requestAnimationFrame(this.draw);
    };

    invalidateSize = () => {
        this.sizeCache = undefined;
        this.lastDrawAt = undefined;
        this.requestRender();
    };

    getOverlayRenderSize(now, cacheMs) {
        const host = this.client.worldRenderer?.canvas;
        const scale = window.devicePixelRatio || 1;
        const cached = this.sizeCache;
        if (cacheMs > 0 && cached?.hostWidth === host?.width && cached?.hostHeight === host?.height &&
            cached?.scale === scale && now - cached.at < cacheMs) return cached;
        const size = { width: this.canvas.clientWidth, height: this.canvas.clientHeight, scale,
            hostWidth: host?.width, hostHeight: host?.height, at: now };
        if (cacheMs > 0) this.sizeCache = size;
        return size;
    }

    draw = () => {
        this.frame = undefined;
        const manager = this.client.widgetManager;
        const root = manager?.root;
        if (!root || this.canvas.hidden) return;
        const now = performance.now();
        const { hudMaxHz, hudSizeCacheMs } = getPerformancePolicy();
        const pointer = this.client.widgetPointer;
        const mouse = pointer ? ((pointer.x | 0) << 16) | (pointer.y | 0) : undefined;
        const urgent = this.presentedRoot !== root || manager.layoutDirty || this.menu || this.drag ||
            mouse !== this.lastDrawMouse;
        const remaining = hudMaxHz > 0 ? 1000 / hudMaxHz - (now - (this.lastDrawAt ?? -Infinity)) : 0;
        if (!urgent && remaining > 0) {
            // Input uses WidgetInputController's persistent hit regions while drawing waits.
            this.drawTimer = setTimeout(this.requestRender, remaining);
            return;
        }
        const {width, height, scale} = this.getOverlayRenderSize(now, hudSizeCacheMs);
        if (!width || !height) return;
        this.lastDrawAt = now;
        this.lastDrawMouse = mouse;
        const bufferWidth = Math.round(width * scale), bufferHeight = Math.round(height * scale);
        if (this.renderCanvas.width !== bufferWidth) this.renderCanvas.width = bufferWidth;
        if (this.renderCanvas.height !== bufferHeight) this.renderCanvas.height = bufferHeight;
        manager.ensureLayout();
        this.renderer.begin(width, height);
        this.minimap.geometry = this.minimap.clickGeometry = undefined;
        const view = this.client.renderer?.minimapView;
        const hitRects = [];
        const options = {manager, textures: this.textures, models: this.models, hitRects,
            worldMap: this.client.worldMap,
            drawMinimap: (widget, x, y) => this.minimap.draw(widget, x, y, view, (this.client.minimapZoom ?? 4) / 4, manager, this.client),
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
            const draw = (uid, drag) => {
                const widget = manager.getWidgetByUid(uid);
                if (!widget || manager.isEffectivelyHidden(uid)) return;
                renderWidgetTreeGL(this.renderer, widget, {...options, origin: manager.getWidgetOffset(widget), drag});
            };
            const drag = this.drag && manager.getWidgetByUid(this.drag.widget.uid) === this.drag.widget &&
                !manager.isEffectivelyHidden(this.drag.widget.uid) ? this.drag : undefined;
            const activePane = manager.getStaticChildrenByParentUid(SIDE_PANELS).find(widget =>
                manager.interfaceParents.has(widget.uid) && !manager.isEffectivelyHidden(widget.uid));
            const activeGroup = manager.interfaceParents.get(activePane?.uid)?.group;
            delete this.canvas.dataset.activeGroup;
            delete this.canvas.dataset.mountedGroup;
            if (activeGroup !== undefined) {
                this.canvas.dataset.activeGroup = this.canvas.dataset.mountedGroup = String(activeGroup);
            }
            this.textures.getFont(496);
            draw(SIDE_MENU_UID, drag);
            const sideRectCount = hitRects.length;
            draw(MAP_CONTAINER);
            const mapRectCount = hitRects.length;
            draw(CHATBOX_PANE);
            draw(PM_CHAT_PANE);
            draw(WORLD_MAP_TARGET_UID);
            for (const [index, {widget, x0, y0, x1, y1}] of hitRects.entries()) {
                const capturesSide = index < sideRectCount && (widget.noClickThrough || widget.onOp || widget.onClick);
                const capturesChat = widget.groupId === CHATBOX_GROUP_ID &&
                    (widget.noClickThrough || widget.isScrollBar || widget.uid === CHATBOX_INPUT_UID);
                const capturesMap = index >= sideRectCount && index < mapRectCount && (widget.noClickThrough || widget.onOp || widget.onClick);
                if (capturesSide || capturesMap || capturesChat || (widget.groupId === WORLD_MAP_GROUP_ID && (widget.noClickThrough || widget.onOp || widget.onClick))) paths.push(`M${x0} ${y0}h${x1 - x0}v${y1 - y0}h${x0 - x1}z`);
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
        // Present the canvas after the full pass has replaced the previous root.
        this.presentedRoot = root;
        this.renderCanvas.hidden = false;
    };
}
