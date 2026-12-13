import { updateWorldEntityMotion } from "./worldEntityMotion.js";

export function tickWorldEntities(host, clientCycle, clientTickPhase) {
    host.worldEntityAnimator.tick(clientCycle);
    host.osrsClient.worldViewManager.interpolateEntities(clientCycle, clientTickPhase);
    updateWorldEntityMotion(host);
}

export function updateAnimatedLocs(host, now, worldEntityMaps = []) {
    let nextFrame = Infinity;
    for (const map of [...host.mapManager.visibleMaps, ...worldEntityMaps]) {
        nextFrame = Math.min(nextFrame, map.updateAnimatedLocs(now));
    }
    return nextFrame;
}

export function getActorTileSelectionKey(tileX, tileY, plane) {
    return ((plane & 3) * 0x40000000 + (tileX & 0x7fff) * 0x8000 + (tileY & 0x7fff)) >>> 0;
}

export function registerActorTileCandidate(winners, key, actor, priority) {
    const current = winners.get(key);
    if (!current || priority > current.priority) winners.set(key, { actor, priority });
}

export function collectRenderableNpcIds(bundles) {
    const ids = new Set();
    for (const { template, instances } of bundles) {
        if (!template?.buffer && !template?.animationReady) continue;
        for (const npc of instances) ids.add(npc.id);
    }
    return ids;
}
