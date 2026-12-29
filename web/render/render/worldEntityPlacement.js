import { actorPosition } from "../../scene_actor.js";

export function playerDeckId(client, player) {
    if ((player?.worldViewId ?? -1) >= 0) return player.worldViewId;
    if (player?.onWorldEntity) return client.worldViewManager.findWorldViewAt(player.x, player.z)?.id;
    return -1;
}

// gm.cb / ih.cq place the occupied scene first, then priority 2, 0 and
// finally 1 in packet order. Placement does not depend on mesh or widget readiness.
export function placeWorldEntities(client, frame) {
    const worlds = client.worldViewManager;
    if (!worlds?.worldViews?.size) return;
    const decks = new Map();
    const localId = playerDeckId(client, frame.local);
    let checkOverlap = false;
    for (const id of client.activeWorldEntityIds) {
        const view = worlds.getWorldView(id), entity = worlds.getWorldEntity(id);
        if (!view || !entity?.hasPosition) continue;
        const type = client.worldEntityTypeLoader?.load(view.configId);
        if (!type) continue;
        decks.set(id, {view, entity, type, hidden: false});
        if (id !== localId && entity.drawMode === 1) checkOverlap = true;
    }
    if (checkOverlap) hideOverlaps(client, frame, decks, decks.get(localId));
    return decks;
}

// er.at uses the full heading for entity bounds. Actor tests
// use xj's sixteen precomputed orientations and signed fixed-point shifts.
function corners({entity, type}, snapped) {
    const {x, z, orientation} = entity.position;
    const angle = (snapped ? (orientation + 64) & 1920 : orientation) * Math.PI / 1024;
    const c = Math.trunc(Math.cos(angle) * 65536), s = Math.trunc(Math.sin(angle) * 65536);
    const scale = snapped ? n => n >> 16 : n => Math.trunc(n / 65536);
    const ox = scale(type.boundsX * c - type.boundsY * s);
    const cx = x + (snapped ? -ox : ox), cz = z + scale(type.boundsX * s + type.boundsY * c);
    const w = type.boundsWidth >> 1, h = type.boundsHeight >> 1;
    const a = scale(w * c - h * s), b = scale(w * s + h * c);
    const d = scale(w * c + h * s), e = scale(h * c - w * s);
    return [[cx - a, cz + b], [cx + d, cz + e], [cx + a, cz - b], [cx - d, cz - e]];
}

function bounds(deck) {
    const [[x0, z0], [x1, z1], [x2, z2], [x3, z3]] = corners(deck, false);
    return {left: Math.min(x0, x1, x2, x3), right: Math.max(x0, x1, x2, x3) + 1,
        top: Math.min(z0, z1, z2, z3), bottom: Math.max(z0, z1, z2, z3) + 1};
}

function intersects(a, b) {
    return a.left <= b.right && b.left <= a.right && a.top <= b.bottom && b.top <= a.bottom;
}

function actorBounds(actor, view, size, fraction) {
    const at = actorPosition(actor, view.now, fraction);
    const inset = actor.path?.lastCycleAt !== undefined ? (size - 1) * 64 : 0;
    const x = Math.floor(at.x * 128) - inset, z = Math.floor(at.z * 128) - inset;
    return {left: x + 1, top: z + 1, right: x + size * 128 - 2, bottom: z + size * 128 - 2};
}

// Intersect segments using a bounded 15-bit slope.
function crosses([x, z], [u, v], [a, b], [p, q]) {
    const slope = (x, z, u, v) => x === u ? (z > v ? -1073741824 : 1073741824) :
        Math.max(-1073741824, Math.min(1073741824, Math.trunc((v - z) * 32768 / (u - x))));
    const m = slope(x, z, u, v), n = slope(a, b, p, q);
    if (m === n) return false;
    const i = z * 32768 - m * x, j = b * 32768 - n * a;
    const dx = Math.trunc((j - i) / (m - n));
    const dz = Math.floor((Math.abs(m) < Math.abs(n) ? i + dx * m : j + dx * n) / 32768);
    return dx >= Math.max(Math.min(x, u), Math.min(a, p)) && dx <= Math.min(Math.max(x, u), Math.max(a, p)) &&
        dz >= Math.max(Math.min(z, v), Math.min(b, q)) && dz <= Math.min(Math.max(z, v), Math.max(b, q));
}

function touchesActor(points, radiusSquared, {left, top, right, bottom}) {
    // cc.cv rejects distant actors against the original
    // footprint before it insets each side by one fine unit.
    const x = (points[0][0] + points[2][0]) / 2, z = (points[0][1] + points[2][1]) / 2;
    const dx = x - Math.max(left - 1, Math.min(x, right + 1));
    const dz = z - Math.max(top - 1, Math.min(z, bottom + 1));
    if (dx * dx + dz * dz > radiusSquared) return false;
    if (points.some(([x, z]) => x >= left && x <= right && z >= top && z <= bottom)) return true;
    const rect = [[left, top], [right, top], [right, bottom], [left, bottom]];
    const between = ([x, z], [a, b], [u, v]) => {
        const t = (x - a) * (u - a) + (z - b) * (v - b);
        return t >= 0 && t <= (u - a) ** 2 + (v - b) ** 2;
    };
    if (rect.some(p => between(p, points[0], points[1]) && between(p, points[1], points[2]))) return true;
    return points.some((p, i) => rect.some((r, j) => crosses(p, points[(i + 1) % 4], r, rect[(j + 1) % 4])));
}

function hideOverlaps(client, view, decks, local) {
    const actors = [], placed = [], ghosts = [];
    for (const actor of [view.local, ...view.players.values()]) {
        if (actor?.level === view.level && playerDeckId(client, actor) === -1) {
            const size = actor.npcTransformationId >= 0 ? client.npcTypeLoader?.load(actor.npcTransformationId)?.size ?? 1 : 1;
            actors.push(actorBounds(actor, view, size, view.playerFraction));
        }
    }
    for (const npc of view.npcs.values()) {
        if (npc.level !== view.level || (npc.worldViewId ?? -1) >= 0) continue;
        const type = client.npcEcs.npcTypeLoader?.load(npc.modelType ?? npc.type);
        if (type?.actions?.some(Boolean)) actors.push(actorBounds(npc, view, npc.size ?? 1));
    }
    for (const deck of decks.values()) {
        if (deck !== local && deck.entity.drawMode === 1) ghosts.push(deck);
        else placed.push(bounds(deck));
    }
    for (const deck of ghosts) {
        const box = bounds(deck), points = corners(deck, true);
        const radiusSquared = (deck.type.boundsWidth >> 1) ** 2 + (deck.type.boundsHeight >> 1) ** 2;
        deck.hidden = placed.some(other => intersects(box, other)) ||
            actors.some(actor => touchesActor(points, radiusSquared, actor));
        placed.push(box);
    }
}
