import { clearLocUpdates, locKey, onLocAddChange } from "./locs.js";
import { onLocAnim, onLocDel } from "./locs2.js";

export function applyWorldEntityLoc(host, entityIndex, type, payload) {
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
            onLocAnim(deck, tile, level, shape, rotation, payload.animId);
            break;
    }
}

export function clearWorldEntityLocs(host, entityIndex) {
    const deck = host.worldEntityLocs.get(entityIndex);
    if (!deck) return;
    clearTimeout(deck.pendingLocReloadFlushTimer);
    for (const timer of deck.locAnimTimers.values()) clearTimeout(timer);
    host.worldEntityLocs.delete(entityIndex);
}
