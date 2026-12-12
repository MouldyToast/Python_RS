import { applyWorldEntityLoc, clearWorldEntityLocs } from "./render/worldEntity.js";
import { disposeStartup, initCache } from "./render/init/cache.js";
import { initOverlays } from "./render/init/overlays.js";
import { clearLocUpdates, getLocUpdates, onLocAddChange } from "./render/locs.js";
import { onLocAnim, onLocAnimationReady, onLocDel } from "./render/locs2.js";
import { SceneRaycaster } from "../game/scene/SceneRaycaster.js";
import { checkInteractions } from "./render/interact/check.js";
import { computeTileAt, screenToRay } from "./render/interact/menu2.js";
import { Renderer } from "../game/render/Renderer.js";
import { getCanvasResolutionScale } from "./render/quality.js";
import { isSupported } from "./render/misc.js";
import { loadScene } from "../scene.js";
import { RoofCutaway } from "./RoofCutaway.js";
import { SceneFrameHold } from "./SceneFrameHold.js";
import { disposeFramebuffers } from "./render/init/framebuffers.js";

export class WebGLOsrsRenderer extends Renderer {
    playerPosUni = new Float32Array(2);
    addedLocs = new Map();
    locOverrides = new Map();
    locAnimationOverrides = new Map();
    locAnimTimers = new Map();
    locMapRevisions = new Map();
    locRevision = 0;
    worldEntityLocs = new Map();
    sceneFrameHold = new SceneFrameHold();
    roofCutaway = new RoofCutaway();
    roofCutawayGeometry = false;

    constructor(osrsClient) {
        super();
        this.osrsClient = osrsClient;
    }

    static isSupported() {
        return isSupported();
    }

    invalidateRoofState() {
        this.roofPlaneLimit = undefined;
        this.scheduleInteractionFrame?.();
    }

    loadScene(position, signal, sceneryVars) {
        const { npcEcs, clientState } = this.osrsClient;
        return loadScene(this, position, signal, sceneryVars, npcEcs, clientState);
    }

    applyWorldEntityLoc(entityIndex, type, payload) {
        applyWorldEntityLoc(this, entityIndex, type, payload);
    }

    clearWorldEntityLocs(entityIndex) {
        clearWorldEntityLocs(this, entityIndex);
    }

    clearSceneFrame() {
        if (this.textureFramebuffer) disposeFramebuffers(this.sceneFrameGL, this.textureFramebuffer);
        this.textureFramebuffer = undefined;
        this.sceneFrameGL = undefined;
        this.sceneFrameHold.reset();
    }

    initCache() {
        initCache(this);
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

    setMapManager(mapManager, scheduleDraw, npcCandidatesProvider, playerCandidatesProvider) {
        this.sceneRaycaster?.clearCache();
        this.mapManager = mapManager;
        this.sceneRaycaster = mapManager && new SceneRaycaster(mapManager, this.osrsClient);
        if (this.sceneRaycaster) {
            this.sceneRaycaster.npcCandidatesProvider = npcCandidatesProvider;
            this.sceneRaycaster.playerCandidatesProvider = playerCandidatesProvider;
            this.sceneRaycaster.roofVisibility = square => ({
                planeLimit: this.roofPlaneLimit ?? 3, mask: this.roofCutaway.getMask(square),
            });
        }
        this.scheduleInteractionFrame = scheduleDraw;
        this.interactionView = undefined;
        this.inputManager?.clearInteraction();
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
        return this.interactionView?.rawPlane | 0;
    }

    checkInteractions() {
        void checkInteractions(this).catch(error => console.warn("Could not pick world targets", error));
    }

    getCanvasResolutionScale(cssWidth, cssHeight) {
        return getCanvasResolutionScale(cssWidth, cssHeight);
    }
}
