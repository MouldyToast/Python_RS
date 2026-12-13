// Widget overlay lifecycle adapted from TSPS. See web/LICENSE-cache-model-reader.
import { getPerformancePolicy } from "../../game/performance/PerformancePolicy.js";
import { hintArrow } from "../../game/HintArrow.js";
import {
    MINIMAP_DOTS_MS, MINIMAP_REFRESH_MS, minimapSignature, minimapDotsSignature,
} from "../../widgets/gl/minimapSignature.js";
import { MinimapRenderer } from "../../widgets/gl/MinimapRenderer.js";
import { renderWidgetTreeGL } from "../../widgets/gl/widgetsGl/renderWidgetTree.js";
import { CHATBOX_GROUP_ID, CHATBOX_INPUT_UID, CHATBOX_PANE, PM_CHAT_PANE } from "../../widgets/gl/chatbox.js";
import { drawWidgetMenu } from "../../widgets/gl/choose-option.js";
import {
    MOUSEOVER_COMPONENT, RESIZABLE_GAMEFRAME_GROUP_ID, SAILING_WIDGET_GROUPS, SIDE_MENU_UID, WELCOME_SCREEN_GROUP_ID,
} from "../../game/OsrsClient.js";

import { WORLD_MAP_GROUP_ID, WORLD_MAP_TARGET_UID } from "../../game/worldMap/WorldMapController.js";

const MAP_CONTAINER = (161 << 16) | 95;
const SIDE_PANELS = (161 << 16) | 75;
const WIDGET_OVERLAY_ANCHORS = new Set([(548 << 16) | 80, (161 << 16) | 73, (164 << 16) | 70]);

function sailingModalTargets(manager) {
    return [...manager.interfaceParents].filter(([uid, {group}]) => {
        if (!SAILING_WIDGET_GROUPS.has(group) || (uid >>> 16) !== RESIZABLE_GAMEFRAME_GROUP_ID ||
            uid === WORLD_MAP_TARGET_UID) return false;
        const target = manager.getWidgetByUid(uid);
        return target && !manager.isDescendantOf(target, SIDE_MENU_UID);
    }).map(([uid]) => uid);
}

export function planWidgetOverlayRedraw(overlays, previous, signatures, rects, clamp) {
    const setChanged = overlays.length !== previous.length || overlays.some((overlay, i) => overlay !== previous[i]);
    const dirtyRects = [];
    let needsFullRedraw = false;
    for (const overlay of overlays) {
        const signature = overlay.signature();
        if (signature === signatures.get(overlay)) continue;
        signatures.set(overlay, signature);
        if (needsFullRedraw) continue;
        const coverage = overlay.coverage?.();
        if (!coverage) {
            needsFullRedraw = true;
            continue;
        }
        dirtyRects.push(...(rects.get(overlay) ?? []));
        for (const rect of coverage) {
            const clipped = clamp(rect);
            if (clipped) dirtyRects.push(clipped);
        }
    }
    return {setChanged, needsFullRedraw, dirtyRects};
}

export class WidgetsOverlay {
    constructor(canvas, renderCanvas, renderer, textures, models, client) {
        this.canvas = canvas;
        this.renderCanvas = renderCanvas;
        this.renderer = renderer;
        this.textures = textures;
        this.models = models;
        this.client = client;
        this.minimap = new MinimapRenderer(renderer, textures, () => this.requestMinimapRender(true));
        this.hitRects = [];
        this.lastWidgetOverlays = [];
        this.lastOverlaySignatures = new WeakMap();
        this.lastOverlayRects = new WeakMap();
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
            this.client.minimapGeometry = undefined;
            cancelAnimationFrame(this.frame);
            clearTimeout(this.drawTimer);
            clearTimeout(this.minimapTimer);
            this.frame = undefined;
            this.hitRects = [];
        }
    }

    requestRender = () => {
        this.needsFullRedraw = true;
        this.scheduleDraw();
    };

    requestMinimapRender = (force = false) => {
        const manager = this.client.widgetManager;
        if (!manager?.minimapWidget && !manager?.compassWidget) return;
        if (force) manager.invalidateWidgetRect(manager.minimapWidget);
        this.scheduleDraw();
    };

    scheduleDraw = () => {
        clearTimeout(this.drawTimer);
        if (!this.canvas.hidden && this.frame === undefined) this.frame = requestAnimationFrame(this.draw);
    };

    updateMinimap(manager, now) {
        clearTimeout(this.minimapTimer);
        const view = this.client.renderer?.minimapView;
        const maps = view?.maps;
        const previous = this.minimapMaps;
        this.minimapMaps = maps;
        if (!view) return;
        if (!previous || maps.length !== previous.length || maps.some((map, i) => map !== previous[i])) {
            manager.invalidateWidgetRect(manager.minimapWidget);
        }
        manager.updateCompassAngle(this.client.renderer.getCameraAngles().yaw);
        const activeHint = hintArrow.type !== 0;
        const deadline = manager.updateMinimap(minimapSignature(this.client, view), now,
            MINIMAP_REFRESH_MS, minimapDotsSignature(view), MINIMAP_DOTS_MS);
        if (Number.isFinite(deadline)) {
            const refreshAt = activeHint ? Math.min(deadline, (Math.floor(now / 200) + 1) * 200) : deadline;
            this.minimapTimer = setTimeout(this.requestMinimapRender, Math.max(1, refreshAt - now));
        }
    }

    drawWidgetOverlays(overlays, phase, options, damage = options.clip) {
        for (const overlay of overlays ?? []) {
            const layer = overlay.drawBelowWidgets ? "below" : overlay.drawBeforeMenu ? "menu" :
                overlay.drawAtAnchor ? "anchor" : "above";
            if (layer !== phase) continue;
            this.renderer.clip(damage);
            const rects = overlay.draw({renderer: this.renderer, textures: this.textures, clip: damage});
            this.lastOverlayRects.set(overlay, rects.map(options.clampOverlayRect).filter(Boolean));
        }
    }

    widgetOverlayAnchor(options, damage = options.clip) {
        let drawn = false;
        return () => {
            if (drawn) return;
            drawn = true;
            this.drawWidgetOverlays(options.overlays, "anchor", options, damage);
        };
    }

    redrawDirtyRects(manager, options, width, height) {
        const dirtyRects = [...this.hitRects.filter(hit => manager.preciseDirtyWidgets.has(hit.widget)),
            ...(options.overlayDamage ?? [])];
        for (const {x0, y0, x1, y1} of dirtyRects) {
            const damage = {x0, y0, x1, y1};
            this.renderer.begin(width, height, damage);
            this.drawWidgetOverlays(options.overlays, "below", options, damage);
            const widgetOverlayAnchorDrawn = this.widgetOverlayAnchor(options, damage);
            for (const uid of [SIDE_MENU_UID, MAP_CONTAINER, CHATBOX_PANE, PM_CHAT_PANE, WORLD_MAP_TARGET_UID,
                ...sailingModalTargets(manager),
                this.client.widgetPointer ? MOUSEOVER_COMPONENT : undefined]) {
                if (uid === undefined) continue;
                const widget = manager.getWidgetByUid(uid);
                if (!widget || manager.isEffectivelyHidden(uid)) continue;
                renderWidgetTreeGL(this.renderer, widget, {...options, damage, widgetOverlayAnchorDrawn,
                    origin: manager.getWidgetOffset(widget)});
            }
            this.drawWidgetOverlays(options.overlays, "menu", options, damage);
            if (this.menu) {
                this.renderer.clip(damage);
                drawWidgetMenu(this.renderer, this.textures, this.menu);
            }
            widgetOverlayAnchorDrawn();
            this.drawWidgetOverlays(options.overlays, "above", options, damage);
        }
        manager.preciseDirtyWidgets.clear();
        return dirtyRects.length > 0;
    }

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
        const urgent = this.presentedRoot !== root || manager.layoutDirty ||
            mouse !== this.lastDrawMouse;
        const remaining = hudMaxHz > 0 ? 1000 / hudMaxHz - (now - (this.lastDrawAt ?? -Infinity)) : 0;
        if (!urgent && remaining > 0) {
            // Input uses WidgetInputController's persistent hit regions while drawing waits.
            this.drawTimer = setTimeout(this.scheduleDraw, remaining);
            return;
        }
        const {width, height, scale} = this.getOverlayRenderSize(now, hudSizeCacheMs);
        if (!width || !height) return;
        const bufferWidth = Math.round(width * scale), bufferHeight = Math.round(height * scale);
        const resized = this.renderCanvas.width !== bufferWidth || this.renderCanvas.height !== bufferHeight;
        let full = this.needsFullRedraw || urgent || resized || this.presentedVersion !== root.renderVersion;
        if (this.renderCanvas.width !== bufferWidth) this.renderCanvas.width = bufferWidth;
        if (this.renderCanvas.height !== bufferHeight) this.renderCanvas.height = bufferHeight;
        manager.ensureLayout();
        this.updateMinimap(manager, now);
        const overlays = (this.client.clientPlugins?.widgetOverlays() ?? []).filter(overlay =>
            manager.rootInterface !== WELCOME_SCREEN_GROUP_ID || !overlay.drawBelowWidgets);
        const clampOverlayRect = ({x, y, w, h}) => {
            const x0 = Math.max(0, Math.floor(x)), y0 = Math.max(0, Math.floor(y));
            const x1 = Math.min(width, Math.ceil(x + w) + 1), y1 = Math.min(height, Math.ceil(y + h) + 1);
            if (x1 > x0 && y1 > y0) return {x0, y0, x1, y1};
        };
        const plan = planWidgetOverlayRedraw(overlays, this.lastWidgetOverlays,
            this.lastOverlaySignatures, this.lastOverlayRects, clampOverlayRect);
        this.lastWidgetOverlays = overlays;
        full ||= plan.setChanged || plan.needsFullRedraw;
        if (!full && !manager.preciseDirtyWidgets.size && !plan.dirtyRects.length) return;
        full ||= Boolean(this.drag);
        const hitRects = [];
        const options = {manager, textures: this.textures, models: this.models, hitRects,
            worldMap: this.client.worldMap, overlays, clampOverlayRect, overlayDamage: plan.dirtyRects,
            minimapRenderer: this.minimap, client: this.client, now, widgetOverlayAnchors: WIDGET_OVERLAY_ANCHORS,
            objTypeLoader: this.client.cs2Types?.objTypeLoader, selectedItem: this.client.clientState.selectedItem,
            clip: {x0: 0, y0: 0, x1: width, y1: height}};
        if (!full) {
            if (this.redrawDirtyRects(manager, options, width, height)) this.lastDrawAt = now;
            return;
        }
        this.needsFullRedraw = false;
        this.lastDrawAt = now;
        this.lastDrawMouse = mouse;
        this.presentedVersion = root.renderVersion;
        manager.preciseDirtyWidgets.clear();
        this.renderer.begin(width, height);
        const widgetOverlayAnchorDrawn = this.widgetOverlayAnchor(options);
        options.widgetOverlayAnchorDrawn = widgetOverlayAnchorDrawn;
        this.drawWidgetOverlays(overlays, "below", options);
        this.minimap.clickGeometry = this.client.minimapGeometry = undefined;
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
            for (const target of sailingModalTargets(manager)) draw(target);
            for (const [index, {widget, x0, y0, x1, y1}] of hitRects.entries()) {
                const capturesSide = index < sideRectCount && (widget.noClickThrough || widget.onOp || widget.onClick);
                const capturesChat = widget.groupId === CHATBOX_GROUP_ID &&
                    (widget.noClickThrough || widget.isScrollBar || widget.uid === CHATBOX_INPUT_UID);
                const capturesMap = index >= sideRectCount && index < mapRectCount && (widget.noClickThrough || widget.onOp || widget.onClick);
                const capturesSailing = SAILING_WIDGET_GROUPS.has(widget.groupId) &&
                    (widget.noClickThrough || widget.onOp || widget.onClick || widget.actions?.some(Boolean));
                const capturesWorldMap = widget.groupId === WORLD_MAP_GROUP_ID &&
                    (widget.noClickThrough || widget.onOp || widget.onClick);
                if (capturesSide || capturesMap || capturesChat || capturesWorldMap || capturesSailing) {
                    paths.push(`M${x0} ${y0}h${x1 - x0}v${y1 - y0}h${x0 - x1}z`);
                }
            }
            if (this.client.widgetPointer && !this.menu) draw(MOUSEOVER_COMPONENT, false);
            this.drawWidgetOverlays(overlays, "menu", options);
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
        widgetOverlayAnchorDrawn();
        this.drawWidgetOverlays(overlays, "above", options);
        this.hitRects = hitRects;
        this.canvas.dataset.root = String(manager.rootInterface);
        // Present the canvas after the full pass has replaced the previous root.
        this.presentedRoot = root;
        this.renderCanvas.hidden = false;
    };
}
