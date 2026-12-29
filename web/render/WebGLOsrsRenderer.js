import { sceneTileHeight } from "../game/scene/SceneGeometry.js";
import { WorldEntityAnimator } from "./WorldEntityAnimator.js";
import { getWorldEntityMovement, pickSeaPoint, projectDeckToWorld } from "./render/worldEntityMotion.js";
import { applyWorldEntityLoc, clearWorldEntityLocs, loadWorldEntityScene, scheduleWorldEntityLocRebuild } from "./render/worldEntity.js";
import { disposeStartup, initCache } from "./render/init/cache.js";
import { initOverlays } from "./render/init/overlays.js";
import { clearLocUpdates, getLocUpdates, onLocAddChange, scheduleLocGeometryUpdate } from "./render/locs.js";
import { getMinimapIcons } from "./render/map.js";
import { clearMinimapIconsForMap, registerMinimapData } from "./render/minimap.js";
import { scheduleInstanceLocRebuild } from "./render/instance.js";
import { onLocAnim, onLocAnimationReady, onLocDel } from "./render/locs2.js";
import { SceneRaycaster } from "../game/scene/SceneRaycaster.js";
import { checkInteractions } from "./render/interact/check.js";
import { computeTileAt, screenToRay } from "./render/interact/menu2.js";
import { GameRenderer } from "../game/GameRenderer.js";
import { getCanvasResolutionScale, getSceneRenderSize } from "./render/quality.js";
import { getRequestedMsaaSamples } from "./render/settings.js";
import { getPerformancePolicy } from "../game/performance/PerformancePolicy.js";
import { isSupported } from "./render/misc.js";
import { loadScene } from "../scene.js";
import { visibleMapArea } from "./MapAreas.js";
import { RoofCutaway } from "./RoofCutaway.js";
import { resolveEffectiveRenderDistanceTiles } from "./render/draw2.js";
import { getPlayerRawPlane } from "./render/camera/roof.js";
import { render } from "./render/frame/render.js";
import { SceneFrameHold } from "./SceneFrameHold.js";
import { disposeFramebuffers } from "./render/init/framebuffers.js";

export class WebGLOsrsRenderer extends GameRenderer {
    playerPosUni = new Float32Array(2);
    followCamFocalXSub = 0;
    followCamFocalZSub = 0;
    cameraPitchPressure = 0;
    followCamFocalLastClientCycle = -1;
    followCamFocalInitialized = false;

    resetFollowFocal() {
        this.cameraPitchPressure = 0;
        this.followCamFocalInitialized = false;
        this.followCamFocalLastClientCycle = -1;
    }
    addedLocs = new Map();
    locOverrides = new Map();
    locAnimationOverrides = new Map();
    locAnimTimers = new Map();
    locMapRevisions = new Map();
    locRevision = 0;
    pendingDoorLocUpdates = new Set();
    pendingLocGeometryUpdates = new Set();
    pendingLocUpdates = new Set();
    locReloadVersions = new Map();
    pendingLocReloadMaps = new Map();
    activeLocReloads = new Map();
    nextLocReloadBatchId = 1;
    pendingLocReloadBatches = new Map();
    queuedLocReloadBatchByMap = new Map();
    worldEntityLocs = new Map();
    worldEntityOverlays = new Map();
    worldEntityAnimator = new WorldEntityAnimator();

    minimapIcons = new Map();

    registerMinimapData(square, mapData) {
        registerMinimapData(this, square, mapData);
    }

    getMinimapIcons(mapX, mapY, level = 0) {
        return getMinimapIcons(this, mapX, mapY, level);
    }

    clearMinimapIconsForMap(mapX, mapY) {
        clearMinimapIconsForMap(this, mapX, mapY);
    }

    getRootPosition(actor) {
        if (!actor.onWorldEntity) return actor;
        const views = this.osrsClient.worldViewManager;
        const view = actor.worldViewId >= 0 ? views.getWorldView(actor.worldViewId) :
            views.findWorldViewAt(actor.x, actor.z);
        const movement = view && getWorldEntityMovement(view, views.getWorldEntity(view.id));
        return movement ? {x: movement.x, z: movement.z, level: 0} : undefined;
    }
    sceneFrameHold = new SceneFrameHold();
    roofCutaway = new RoofCutaway();
    roofCutawayGeometry;

    constructor(osrsClient) {
        super(osrsClient);
        this.roofCutawayGeometry = osrsClient.clientPlugins.roofCutawayEnabled();
    }

    static isSupported() {
        return isSupported();
    }

    invalidateRoofState() {
        this.roofPlaneLimit = undefined;
        this.scheduleInteractionFrame?.();
    }

    render(host, time) {
        const roofCutawayGeometry = this.osrsClient.clientPlugins.roofCutawayEnabled();
        if (roofCutawayGeometry !== this.roofCutawayGeometry) {
            this.roofCutawayGeometry = roofCutawayGeometry;
            host.clearMaps();
        }
        this.onRenderStart(time);
        try {
            return render(host, time);
        } finally {
            this.onRenderEnd();
        }
    }

    loadScene(position, signal, sceneryVars) {
        this.roofCutawayGeometry = this.osrsClient.clientPlugins.roofCutawayEnabled();
        const { npcEcs, clientState } = this.osrsClient;
        return loadScene(this, position, signal, sceneryVars, npcEcs, clientState);
    }

    applyWorldEntityLoc(entityIndex, type, payload, receivedAt) {
        applyWorldEntityLoc(this, entityIndex, type, payload, receivedAt);
    }

    reloadMultiLocSquare(mapX, mapY, group) {
        if (this.instanceHost?.instance) scheduleInstanceLocRebuild(this.instanceHost, this.instanceHost.instance);
        else scheduleLocGeometryUpdate(this, mapX, mapY, group);
    }

    loadWorldEntityScene(entityIndex) {
        const view = this.osrsClient.worldViewManager.getWorldView(entityIndex);
        if (view && this.deckHost) return loadWorldEntityScene(this, view, this.deckHost, performance.now());
    }

    getOverlayMapForEntity(entityIndex) {
        return this.worldEntityOverlays.get(entityIndex)?.meshes?.values().next().value;
    }

    scheduleWorldEntityLocRebuild(entityIndex) {
        scheduleWorldEntityLocRebuild(this, entityIndex);
    }

    clearWorldEntityLocs(entityIndex, options) {
        clearWorldEntityLocs(this, entityIndex, options);
    }

    clearSceneFrame() {
        if (this.textureFramebuffer) disposeFramebuffers(this.sceneFrameGL, this.textureFramebuffer);
        this.textureFramebuffer = undefined;
        this.sceneFrameGL = undefined;
        this.sceneFrameHold.reset();
    }

    initCache() {
        this.applyPerformancePolicy(getPerformancePolicy());
        initCache(this);
    }

    applyPerformancePolicy(policy) {
        this.msaaEnabled = policy.sceneMsaaSamples > 0;
        this.performanceMsaaSamples = policy.sceneMsaaSamples;
        this.colorBanding = policy.colorBanding;
        this.scheduleInteractionFrame?.();
    }

    getFrameRenderDistanceTiles() {
        return resolveEffectiveRenderDistanceTiles(this);
    }

    getRequestedMsaaSamples() {
        return getRequestedMsaaSamples(this);
    }

    getSceneRenderSize(canvas) {
        return getSceneRenderSize(this, canvas);
    }

    disposeStartup() {
        disposeStartup(this);
    }

    initOverlays() {
        return initOverlays(this);
    }

    onLocAddChange(locId, tile, level, shape, rotation) {
        onLocAddChange(this, locId, tile, level, shape, rotation);
    }

    onLocDel(tile, level, shape, rotation) {
        onLocDel(this, tile, level, shape, rotation);
    }

    onLocAnim(tile, level, shape, rotation, animId) {
        onLocAnim(this, tile, level, shape, rotation, animId);
    }

    onLocAnimationReady(overrides) {
        onLocAnimationReady(this, overrides);
    }

    clearLocUpdates(zone) {
        clearLocUpdates(this, zone);
    }

    getLocUpdates(mapX, mapY) {
        return getLocUpdates(this, mapX, mapY);
    }

    updateSceneGeometry(worldToScreen, heightSampler) {
        this.osrsClient.sceneGeometry = {
            worldToScreen,
            tileHeight: (x, y, plane, anchorX, anchorY) => sceneTileHeight(heightSampler, x, y, plane, anchorX, anchorY),
        };
    }

    setMapManager(mapManager, scheduleDraw, npcCandidatesProvider, playerCandidatesProvider) {
        this.sceneRaycaster?.clearCache();
        this.mapManager = mapManager;
        if (mapManager) {
            const previousOnMapRemoved = mapManager.onMapRemoved;
            mapManager.onMapRemoved = (mapX, mapY) => {
                if (this.mapManager === mapManager) {
                    this.clearMinimapIconsForMap(mapX, mapY);
                    this.osrsClient.releaseMinimapFloors?.(mapX, mapY);
                }
                previousOnMapRemoved?.(mapX, mapY);
            };
        }
        this.sceneRaycaster = mapManager && new SceneRaycaster(mapManager, this.osrsClient);
        if (this.sceneRaycaster) {
            this.sceneRaycaster.mapAreaProvider = () => visibleMapArea(this);
            this.sceneRaycaster.worldEntityMapsProvider = () => this.interactionView?.deckSquares ?? [];
            this.sceneRaycaster.worldEntityTransformProvider = square => this.getWorldEntityTransformForMap(square);
            this.sceneRaycaster.npcCandidatesProvider = npcCandidatesProvider;
            this.sceneRaycaster.playerCandidatesProvider = playerCandidatesProvider;
            this.sceneRaycaster.roofVisibility = square => square.worldViewId === undefined ? ({
                planeLimit: this.roofPlaneLimit ?? 3, mask: this.roofCutaway.getMask(square),
            }) : undefined;
        }
        this.scheduleInteractionFrame = scheduleDraw;
        this.clearSceneInteractions();
    }

    setInteractionView(frame) {
        const previous = this.interactionView;
        for (const {worldViewId} of previous?.deckSquares ?? []) {
            const next = frame.placements?.get(worldViewId);
            if (!next || next.hidden || next.view !== previous.placements.get(worldViewId).view) {
                // Cancel rays and menus from the previous deck. An unconsumed
                // click will be picked against this frame's visible squares.
                this.clearSceneInteractions(true);
                break;
            }
        }
        this.interactionView = frame;
    }

    clearSceneInteractions(keepQueuedClick = false) {
        this.interactionView = undefined;
        this.osrsClient.sceneGeometry = undefined;
        if (!keepQueuedClick || this.inputManager?.consumed) this.inputManager?.clearInteraction();
        this.closeWorldMenu?.();
        this.pendingInteractionClick = undefined;
        this.pendingHover = undefined;
        this.osrsClient?.setWorldMenuEntries([]);
    }

    screenToRay(mouseX, mouseY) {
        return screenToRay(this, mouseX, mouseY);
    }

    computeTileAt(ray) {
        return computeTileAt(this, ray);
    }

    getPlayerRawPlane() {
        return getPlayerRawPlane(this);
    }

    getControlledPlayerWorldViewId() {
        return this.interactionView?.worldViewId;
    }

    getWorldEntityTransformForMap(square) {
        const frame = this.interactionView;
        const modelView = this.worldEntityAnimator.getTransform(square.worldViewId)?.modelView;
        if (frame && modelView) return {view: frame.view.viewMatrix, modelView,
            originX: frame.baseX + 32, originZ: frame.baseZ + 32};
    }

    projectDeckToWorld(id, x, z) {
        return projectDeckToWorld(this, id, x, z);
    }

    pickSeaPointAt(id, ray) {
        return pickSeaPoint(this, id, ray);
    }

    checkInteractions() {
        void checkInteractions(this).catch(error => console.warn("Could not pick world targets", error));
    }

    getCanvasResolutionScale(cssWidth, cssHeight) {
        return getCanvasResolutionScale(this, cssWidth, cssHeight);
    }
}
