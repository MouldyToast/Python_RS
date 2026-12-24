import { LoadingMessageOverlay } from "./LoadingMessageOverlay.js";
import { getUiRenderMetrics, widgetPoint } from "../UiScale.js";
// Widget overlay lifecycle adapted from TSPS. See web/LICENSE-cache-model-reader.
import { getPerformancePolicy } from "../../game/performance/PerformancePolicy.js";
import { hintArrow } from "../../game/HintArrow.js";
import {
    MINIMAP_DOTS_MS, MINIMAP_REFRESH_MS, minimapSignature, minimapDotsSignature,
} from "../../widgets/gl/minimapSignature.js";
import { MinimapRenderer } from "../../widgets/gl/MinimapRenderer.js";
import { renderWidgetTreeGL } from "../../widgets/gl/widgetsGl/renderWidgetTree.js";
import { CHATBOX_GROUP_ID, CHATBOX_INPUT_UID, CHATBOX_PANE, PM_CHAT_PANE } from "../../widgets/gl/chatbox.js";
import { isPauseButtonWidget } from "../../widgets/menu/utils.js";
import { drawWidgetMenu } from "../../widgets/gl/choose-option.js";
import {
    MOUSEOVER_COMPONENT, RESIZABLE_GAMEFRAME_GROUP_ID, SIDE_MENU_UID, WELCOME_SCREEN_GROUP_ID,
} from "../../game/OsrsClient.js";


// In the revision 243 widget tree, 161:92 contains the atmosphere
// mount before the minimap, chat and side panel (161:95–97).
const OVERLAY_ATMOSPHERE = (161 << 16) | 1;
const MAP_CONTAINER = (161 << 16) | 95;
const SIDE_PANELS = (161 << 16) | 75;
const WIDGET_OVERLAY_ANCHORS = new Set([(548 << 16) | 80, (161 << 16) | 73, (164 << 16) | 70]);

const GAMEFRAME_DRAW_ROOTS = [OVERLAY_ATMOSPHERE, SIDE_MENU_UID, MAP_CONTAINER, CHATBOX_PANE, PM_CHAT_PANE];

function mountedDrawTargets(manager) {
    return [...manager.interfaceParents.keys()].filter(uid => {
        if ((uid >>> 16) !== manager.rootInterface) return false;
        const target = manager.getWidgetByUid(uid);
        return target && !GAMEFRAME_DRAW_ROOTS.some(root => manager.isDescendantOf(target, root));
    });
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
    loadingMessageOverlay = new LoadingMessageOverlay();
    constructor(canvas, renderCanvas, renderer, textures, models, client) {
        this.canvas = canvas;
        this.renderCanvas = renderCanvas;
        this.renderer = renderer;
        this.textures = textures;
        this.models = models;
        this.client = client;
        this.minimap = new MinimapRenderer(renderer);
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
            this.scheduleDraw();
        } else {
            this.renderCanvas.hidden = true;
            this.presentedRoot = undefined;
            this.menu = undefined;
            this.minimap.clickGeometry = undefined;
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

    redrawDirtyRects(manager, options, renderWidth, renderHeight) {
        const dirtyRects = [...this.hitRects.filter(hit => manager.preciseDirtyWidgets.has(hit.widget)),
            ...(options.overlayDamage ?? [])];
        for (const {x0, y0, x1, y1} of dirtyRects) {
            const damage = {x0, y0, x1, y1};
            this.renderer.begin(renderWidth, renderHeight, damage);
            this.drawWidgetOverlays(options.overlays, "below", options, damage);
            const widgetOverlayAnchorDrawn = this.widgetOverlayAnchor(options, damage);
            for (const uid of [...GAMEFRAME_DRAW_ROOTS, ...mountedDrawTargets(manager),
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

    invalidatePaletteCaches() {
        this.textures.invalidatePaletteCaches();
        this.models.invalidatePaletteCaches();
        this.requestRender();
    }

    invalidateSize = () => {
        this.lastDrawAt = undefined;
        this.requestRender();
    };

    get layoutViewport() {
        return {clientWidth: this.client.widgetManager.canvasWidth, clientHeight: this.client.widgetManager.canvasHeight};
    }

    point(event) {
        return widgetPoint(this.canvas, event, this.cssScale ?? 1);
    }

    getOverlayRenderSize() {
        return getUiRenderMetrics(this.canvas.clientWidth, this.canvas.clientHeight, window.devicePixelRatio || 1,
            this.client.widgetManager.rootInterface === RESIZABLE_GAMEFRAME_GROUP_ID);
    }

    draw = () => {
        this.frame = undefined;
        const manager = this.client.widgetManager;
        const root = manager?.root;
        if (!root || this.canvas.hidden) return;
        if (this.client.pendingWidgetPacket || root.initializing || root.mountingSubInterface ||
            root.pendingModalLayout) return this.scheduleDraw();
        const now = performance.now();
        const { hudMaxHz } = getPerformancePolicy();
        const pointer = this.client.widgetPointer;
        const mouse = pointer ? ((pointer.x | 0) << 16) | (pointer.y | 0) : undefined;
        const changed = this.presentedRoot !== root || mouse !== this.lastDrawMouse;
        const urgent = changed || manager.isAnyRootDirty();
        const remaining = hudMaxHz > 0 ? 1000 / hudMaxHz - (now - (this.lastDrawAt ?? -Infinity)) : 0;
        if (!urgent && remaining > 0) {
            // Input uses WidgetInputController's persistent hit regions while drawing waits.
            this.drawTimer = setTimeout(this.scheduleDraw, remaining);
            return;
        }
        const {width, height, bufferWidth, bufferHeight, cssScale, renderScale} = this.getOverlayRenderSize();
        if (!width || !height) return;
        const resized = this.renderCanvas.width !== bufferWidth || this.renderCanvas.height !== bufferHeight;
        let full = this.needsFullRedraw || changed || resized || this.cssScale !== cssScale;
        this.cssScale = cssScale;
        if (this.renderCanvas.width !== bufferWidth) this.renderCanvas.width = bufferWidth;
        if (this.renderCanvas.height !== bufferHeight) this.renderCanvas.height = bufferHeight;
        manager.validateAllLayouts();
        this.updateMinimap(manager, now);
        if (manager.childRebuilds.size) {
            manager.flushChildRebuilds(new Map(this.hitRects.map(hit => [hit.widget, hit])));
        }
        const refreshHits = manager.dirtyRoots.size || manager.preciseDirtyRects.length;
        full ||= manager.globalDirty;
        if (this.loadingMessageOverlay.update(now, this.client.stateMachine?.getState(), this.client.worldRenderer?.mapManager)) full = true;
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
        if (!full && !refreshHits && !manager.preciseDirtyWidgets.size && !plan.dirtyRects.length) return;
        full ||= Boolean(this.drag) || manager.rootInterface !== RESIZABLE_GAMEFRAME_GROUP_ID;
        const hitRects = [];
        const options = {manager, textures: this.textures, models: this.models, hitRects,
            worldMap: this.client.worldMap, overlays, clampOverlayRect, overlayDamage: plan.dirtyRects,
            minimapRenderer: this.minimap, client: this.client, now, widgetOverlayAnchors: WIDGET_OVERLAY_ANCHORS,
            objTypeLoader: this.client.cs2Types?.objTypeLoader, selectedItem: this.client.clientState.selectedItem,
            clip: {x0: 0, y0: 0, x1: width, y1: height}};
        // A layer clips its descendants. Repaint its old bounds only while the
        // layer itself is still there, unchanged. Otherwise clear the canvas.
        if (!full && refreshHits && !this.menu && !this.loadingMessageOverlay.sceneLoading) {
            const damage = {x0: width, y0: height, x1: 0, y1: 0};
            const include = rect => {
                damage.x0 = Math.min(damage.x0, rect.x0);
                damage.y0 = Math.min(damage.y0, rect.y0);
                damage.x1 = Math.max(damage.x1, rect.x1);
                damage.y1 = Math.max(damage.y1, rect.y1);
            };
            const pending = new Set(manager.dirtyRoots);
            for (const hit of this.hitRects) {
                const w = hit.widget;
                if (manager.preciseDirtyWidgets.has(w)) include(hit);
                if (!pending.has(w) || w.type !== 0 || manager.isEffectivelyHidden(w.uid)) continue;
                const origin = manager.getWidgetOffset(w);
                if (hit.x !== origin.x + w.x || hit.y !== origin.y + w.y ||
                    hit.x1 !== Math.min(width, hit.x + w.width) || hit.y1 !== Math.min(height, hit.y + w.height)) continue;
                pending.delete(w);
                include(hit);
            }
            if (!pending.size) {
                for (const rect of plan.dirtyRects) include(rect);
                for (const rect of manager.preciseDirtyRects) include(rect);
                options.damage = damage;
                options.refreshHits = true;
            }
        }
        if (!full && !refreshHits) {
            if (this.redrawDirtyRects(manager, options, bufferWidth / renderScale, bufferHeight / renderScale)) this.lastDrawAt = now;
            return;
        }
        this.needsFullRedraw = false;
        this.lastDrawAt = now;
        this.lastDrawMouse = mouse;
        manager.consumeAllRootDirty();
        this.renderer.begin(bufferWidth / renderScale, bufferHeight / renderScale, options.damage);
        const widgetOverlayAnchorDrawn = this.widgetOverlayAnchor(options, options.damage);
        options.widgetOverlayAnchorDrawn = widgetOverlayAnchorDrawn;
        this.drawWidgetOverlays(overlays, "below", options, options.damage);
        if (!options.damage || manager.isEffectivelyHidden(manager.minimapWidget?.uid)) {
            this.minimap.clickGeometry = this.client.minimapGeometry = undefined;
        }
        if (manager.rootInterface !== RESIZABLE_GAMEFRAME_GROUP_ID) {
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
            draw(OVERLAY_ATMOSPHERE);
            const sideRectStart = hitRects.length;
            draw(SIDE_MENU_UID, drag);
            const sideRectCount = hitRects.length;
            draw(MAP_CONTAINER);
            const mapRectCount = hitRects.length;
            draw(CHATBOX_PANE);
            draw(PM_CHAT_PANE);
            const modalRectStart = hitRects.length;
            for (const target of mountedDrawTargets(manager)) draw(target, drag);
            const modals = new Set([...manager.interfaceParents.values()].filter(p => p.type === 0).map(p => p.group));
            for (const [index, {widget, x0, y0, x1, y1}] of hitRects.entries()) {
                const capturesSide = index >= sideRectStart && index < sideRectCount && (widget.noClickThrough || widget.onOp || widget.onClick);
                const capturesChat = widget.groupId === CHATBOX_GROUP_ID &&
                    (widget.noClickThrough || widget.isScrollBar || widget.uid === CHATBOX_INPUT_UID);
                const capturesMap = index >= sideRectCount && index < mapRectCount && (widget.noClickThrough || widget.onOp || widget.onClick);
                const capturesModal = index >= modalRectStart &&
                    (widget.noClickThrough || widget.onOp || widget.onClick || widget.actions?.some(Boolean) ||
                        (modals.has(widget.groupId) && (widget.fileId !== 0 || widget.type !== 0)));
                if (capturesSide || capturesMap || capturesChat || capturesModal || isPauseButtonWidget(manager, widget)) {
                    paths.push(`M${x0 * cssScale} ${y0 * cssScale}h${(x1 - x0) * cssScale}v${(y1 - y0) * cssScale}h${(x0 - x1) * cssScale}z`);
                }
            }
            if (this.client.widgetPointer && !this.menu) draw(MOUSEOVER_COMPONENT, false);
            this.drawWidgetOverlays(overlays, "menu", options, options.damage);
            if (this.menu) {
                const {widget, itemId, x, y, width, height} = this.menu;
                if (widget && (manager.getWidgetByUid(widget.uid) !== widget || manager.isEffectivelyHidden(widget.uid) ||
                    widget.itemId !== itemId || widget.itemQuantity !== this.menu.count ||
                    manager.groups.get(widget.groupId)?.mountId !== this.menu.mountId)) this.menu = undefined;
                else {
                    paths.push(`M${x * cssScale} ${y * cssScale}h${width * cssScale}v${height * cssScale}h-${width * cssScale}z`);
                    if (this.menu.submenu) {
                        const sub = this.menu.submenu;
                        paths.push(`M${sub.x * cssScale} ${sub.y * cssScale}h${sub.width * cssScale}v${sub.height * cssScale}h-${sub.width * cssScale}z`);
                    }
                    this.renderer.clip(options.clip);
                    drawWidgetMenu(this.renderer, this.textures, this.menu);
                }
            }
            // Restrict pointer capture to widget regions while the render canvas draws the full interface.
            this.canvas.style.clipPath = paths.length ? `path("${paths.join(" ")}")` : "inset(100%)";
        }
        widgetOverlayAnchorDrawn();
        this.drawWidgetOverlays(overlays, "above", options, options.damage);
        if (this.loadingMessageOverlay.sceneLoading) {
            this.renderer.clip(options.clip);
            this.loadingMessageOverlay.draw(this.renderer);
        }
        this.hitRects = hitRects;
        this.canvas.dataset.root = String(manager.rootInterface);
        // Present the canvas after the full pass has replaced the previous root.
        this.presentedRoot = root;
        this.renderCanvas.hidden = false;
    };
}
