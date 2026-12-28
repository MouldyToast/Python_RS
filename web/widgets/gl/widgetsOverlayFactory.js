// Create the separate widget pass, as in TSPS.
import { createPlayerSequenceLoaders } from "../../rs/model/seq/SeqFrameLoader.js";
import { ChatheadFactory } from "../../render/ChatheadFactory.js";
import { PlayerChatheadFactory } from "../../render/PlayerChatheadFactory.js";
import { getAppearance } from "../../rs/config/player/PlayerAppearance.js";
import { GLRenderer } from "./renderer.js";
import { TextureCache } from "./texture-cache.js";
import { GAMEFRAME_DRAW_ROOTS, WidgetsOverlay } from "../../ui/devoverlay/WidgetsOverlay.js";
import { Model2DRenderer } from "../../ui/model/Model2DRenderer.js";
import { CacheIndex } from "../../rs/cache/CacheIndex.js";
import { IndexModelLoader } from "../../rs/model/ModelLoader.js";
import { ItemIconRenderer } from "../../ui/item/ItemIconRenderer.js";
import { MOUSEOVER_COMPONENT, RESIZABLE_GAMEFRAME_GROUP_ID } from "../../game/OsrsClient.js";

export function computeWidgetRoots(manager, mouseover) {
    if (manager.rootInterface !== RESIZABLE_GAMEFRAME_GROUP_ID) {
        for (const root of manager.getAllGroupRoots(manager.rootInterface)) manager.registerRootWidget(root);
    } else {
        for (const uid of GAMEFRAME_DRAW_ROOTS) {
            const root = manager.getWidgetByUid(uid);
            if (root) manager.registerRootWidget(root);
        }
        for (const uid of manager.interfaceParents.keys()) {
            if (uid >>> 16 !== manager.rootInterface) continue;
            const target = manager.getWidgetByUid(uid);
            if (target && !GAMEFRAME_DRAW_ROOTS.some(root => manager.isDescendantOf(target, root))) {
                manager.registerRootWidget(target);
            }
        }
        const pointer = mouseover && manager.getWidgetByUid(MOUSEOVER_COMPONENT);
        if (pointer) manager.registerRootWidget(pointer);
    }
    return manager.rootWidgets;
}

export function createWidgetsOverlay(host, client, manifest) {
    const canvas = document.createElement("canvas");
    canvas.className = "widget-overlay";
    canvas.tabIndex = 0;
    canvas.hidden = true;
    canvas.setAttribute("aria-label", "Game interfaces");
    // TSPS treats widget rendering and world hit testing independently.
    const renderCanvas = document.createElement("canvas");
    renderCanvas.className = "widget-overlay-render";
    renderCanvas.hidden = true;
    renderCanvas.setAttribute("aria-hidden", "true");
    const renderer = new GLRenderer(renderCanvas);
    const redraw = () => overlay.requestRender();
    const modelLoader = new IndexModelLoader(new CacheIndex(7, manifest.indices[7], undefined, undefined, client.fetchGroup));
    const itemIcons = new ItemIconRenderer(modelLoader, client.cs2Factory.getTextureLoader());
    const textures = new TextureCache(renderer, client.getSpriteCache(manifest), redraw, itemIcons);
    const models = new Model2DRenderer(modelLoader, renderer, redraw);
    const repaintHeads = () => {
        const manager = client.widgetManager;
        if (!manager?.root) return;
        for (const widget of manager.modelWidgets) manager.invalidateWidgetRender(widget);
        if (manager.modelWidgets.size) overlay.scheduleDraw();
    };
    let chatheadFactory, playerChatheadFactory;
    models.renderModelCanvas = widget => {
        const appearance = widget.isPlayerChathead
            ? widget.playerAppearance ?? getAppearance(client.renderer?.localPlayer) : undefined;
        const npcId = widget.isNpcChathead ? widget.npcTypeId : appearance?.npcTransformationId;
        let model;
        if (npcId >= 0) {
            const base = client.npcTypeLoader.load(npcId);
            const resolved = base?.transforms ? base.transform(client.cs2Vm.varManager, client.npcTypeLoader) : base;
            chatheadFactory ??= new ChatheadFactory(modelLoader, client.textureLoader, repaintHeads);
            model = chatheadFactory.get(widget.isNpcChathead ? resolved ?? base : resolved);
        } else if (appearance) {
            playerChatheadFactory ??= new PlayerChatheadFactory(modelLoader, client.textureLoader,
                client.idkTypeLoader, client.objTypeLoader, repaintHeads);
            model = playerChatheadFactory.get(appearance);
        }
        if (model) return models.renderModelInstanceToCanvasExtents(model, widget);
    };
    const onFramesLoaded = () => {
        for (const entry of models.animatedModelMemo.values()) entry.key = undefined;
        repaintHeads();
    };
    Object.assign(models, createPlayerSequenceLoaders(new AbortController().signal, onFramesLoaded,
        client.seqTypeLoader, client.cacheAnimationLoaders));
    const overlay = new WidgetsOverlay(canvas, renderCanvas, renderer, textures, models, client, computeWidgetRoots);
    host.append(renderCanvas, canvas);
    new ResizeObserver(overlay.invalidateSize).observe(canvas);
    return overlay;
}
