import { clearLocUpdates, getLocUpdates, locKey, onLocAddChange } from "./locs.js";
import { onLocAnim, onLocDel } from "./locs2.js";

export function applyWorldEntityLoc(host, entityIndex, type, payload, receivedAt) {
    if (type === "zone_partial") return;
    let deck = host.worldEntityLocs.get(entityIndex);
    if (!deck) {
        deck = {
            osrsClient: host.osrsClient,
            addedLocs: new Map(),
            locOverrides: new Map(),
            locAnimationOverrides: new Map(),
            locAnimTimers: new Map(),
            locMapRevisions: new Map(),
            locRevision: 0,
            locReloadFlushDelay: 150,
            beginLocReloadBatch: () => scheduleWorldEntityLocRebuild(host, entityIndex),
        };
        host.worldEntityLocs.set(entityIndex, deck);
    }

    const { tile, level, shape, rotation } = payload;
    switch (type) {
        case "zone_full":
            clearLocUpdates(deck, payload);
            break;
        case "loc_add_change":
            onLocAddChange(deck, payload.locId, tile, level, shape, rotation);
            deck.addedLocs.get(locKey(tile.x, tile.y, level, shape)).opFlags = payload.opFlags;
            break;
        case "loc_del":
            onLocDel(deck, tile, level, shape, rotation);
            break;
        case "loc_anim":
            onLocAnim(deck, tile, level, shape, rotation, payload.animId, receivedAt);
            break;
    }
}

export function clearWorldEntityLocs(host, entityIndex, {keepView = false} = {}) {
    const deck = host.worldEntityLocs.get(entityIndex);
    if (!keepView) clearWorldEntity(host, entityIndex);
    if (!deck) return;
    clearTimeout(deck.pendingLocReloadFlushTimer);
    for (const timer of deck.locAnimTimers.values()) clearTimeout(timer);
    host.worldEntityLocs.delete(entityIndex);
}

// The native rebuild contains a compact deck. Position it at the centre chunk
// of the instance worker's padded destination scene, using its native base.
function deckTemplates(view) {
    return view.templateChunks.map(plane => Array.from({length: 13}, (_, x) =>
        Array.from({length: 13}, (_, z) => plane[x - 6]?.[z - 6] ?? -1)));
}

export async function loadWorldEntityScene(host, view, context, now) {
    const id = view.id;
    const previous = host.worldEntityOverlays.get(id);
    previous?.controller.abort();
    const controller = new AbortController();
    const {signal} = controller;
    const meshes = new Map();
    const overlay = {view, context, controller, loading: true, retryAt: now + 250,
        type: previous?.type, sources: previous?.sources, meshes: previous?.meshes};
    host.worldEntityOverlays.set(id, overlay);
    const current = () => !signal.aborted && host.worldEntityOverlays.get(id) === overlay;
    try {
        // Sample the loc packets after the rebuild and info group has been handled.
        await Promise.resolve();
        if (!current()) return;
        const client = host.osrsClient;
        overlay.type = client.worldEntityTypeLoader?.load(view.configId);
        if (overlay.type && previous?.type !== overlay.type) {
            host.worldEntityAnimator.addEntity(id, overlay.type, Math.floor(now / 20), client);
        }
        const locs = host.worldEntityLocs.get(id);
        const locUpdates = locs && getLocUpdates(locs);
        globalThis.sceneProbe?.view(signal, "entity", id, view.baseX >> 3, view.baseY >> 3);
        const {squares: sources, mapData} = await context.workerPool.queueLoad("instance-terrain", {
            instance: {templateChunks: deckTemplates(view), regionX: view.baseX >> 3, regionY: view.baseY >> 3},
            worldEntity: true, sceneryVars: context.sceneryVars(), locUpdates,
            level: host.getPlayerRawPlane(), smoothTerrain: context.smoothTerrain,
            minimizeDrawCalls: context.minimizeDrawCalls, roofCutawayGeometry: host.roofCutawayGeometry,
            textureIdIndexMap: context.textureIdIndexMap, textureSize: context.textureSize,
            loadedTextureIds: new Set(context.layers.keys()),
        }, signal);
        const destination = {sources, meshes, mapData, entityIndex: id, locAnimationOverrides: locUpdates?.locAnimationOverrides};
        for (const [key, square] of sources) {
            if (!current()) return;
            if (square.hasTemplate) {
                await context.installSquare(key, square, current, signal, destination);
                const mesh = meshes.get(key);
                if (mesh) mesh.interactionPlane = overlay.type?.basePlane ?? 0;
            }
        }
        if (!current()) return;
        if (!meshes.size) throw new Error("World entity has no deck meshes");
        releaseMeshes(overlay.meshes);
        overlay.sources = sources;
        overlay.meshes = meshes;
    } catch (error) {
        if (current()) {
            overlay.dirty = true;
            console.warn("Could not load world entity scene", id, error);
        }
    } finally {
        globalThis.sceneProbe?.mark(signal, "viewEnd", {installed: overlay.meshes === meshes, aborted: signal.aborted});
        if (overlay.meshes !== meshes) releaseMeshes(meshes);
        overlay.loading = false;
        if (current()) context.scheduleDraw();
    }
}

export function ensureWorldEntityOverlaysLoaded(host, context, now) {
    for (const view of host.osrsClient.worldViewManager.worldViews.values()) {
        const overlay = host.worldEntityOverlays.get(view.id);
        if (overlay?.context === context && overlay.view === view &&
            (overlay.loading || overlay.meshes?.size && !overlay.dirty || now < overlay.retryAt)) continue;
        void loadWorldEntityScene(host, view, context, now);
    }
}

export function scheduleWorldEntityLocRebuild(host, id) {
    const overlay = host.worldEntityOverlays?.get(id);
    if (overlay) overlay.dirty = true;
    host.scheduleInteractionFrame?.();
}

function releaseMeshes(meshes) {
    for (const mesh of meshes?.values() ?? []) mesh.delete();
}

function clearWorldEntity(host, id) {
    const overlay = host.worldEntityOverlays?.get(id);
    overlay?.controller.abort();
    releaseMeshes(overlay?.meshes);
    host.worldEntityOverlays?.delete(id);
    host.worldEntityAnimator?.removeEntity(id);
}

export function clearWorldEntityOverlays(host, context) {
    for (const [id, overlay] of host.worldEntityOverlays) {
        if (overlay.context === context) clearWorldEntity(host, id);
    }
}
