// The root and each deck have independent fine-coordinate origins. Keep
// class476.method11430's float matrix out of the continuous 3D transform.
import { sailingCameraTarget } from "../../render/render/worldEntityMotion.js";
import { actorPosition } from "../../scene_actor.js";

const f = Math.fround;

export function deckProjection(view, entity, type, [baseX, baseY] = [0, 0]) {
    const {x, z, orientation} = entity.position;
    const half = f((orientation & 2047) * Math.PI / 1024) / 2;
    const s = f(Math.sin(half)), c = f(Math.cos(half));
    const cos = f(f(c * c) - f(s * s)), sin = f(2 * f(s * c));
    const cx = view.sizeX * 64 + type.baseXOffset;
    const cz = view.sizeY * 64 + type.baseYOffset;
    const tx = x - baseX * 128, tz = z - baseY * 128;
    return {
        view, entity, type, level: view.level ?? type.basePlane,
        project(tileX, tileZ, relative = false) {
            // NPC_INFO is deck-local. Players and item snapshots include the deck base.
            const dx = Math.floor((tileX - (relative ? 0 : view.baseX)) * 128) - cx;
            const dz = Math.floor((tileZ - (relative ? 0 : view.baseY)) * 128) - cz;
            return {
                x: baseX + Math.trunc(f(f(tx + f(sin * dz)) + f(cos * dx))) / 128,
                z: baseY + Math.trunc(f(f(tz - f(sin * dx)) + f(cos * dz))) / 128,
            };
        },
    };
}

export function playerDeckId(client, player) {
    if ((player?.worldViewId ?? -1) >= 0) return player.worldViewId;
    if (player?.onWorldEntity) return client.worldViewManager.findWorldViewAt(player.x, player.z)?.id;
    return -1;
}

export function minimapWorlds(client, view) {
    const worlds = client.worldViewManager;
    if (!worlds?.worldViews?.size) return view;
    const decks = new Map();
    const localId = playerDeckId(client, view.local);
    let checkOverlap = false;
    // Old 3D meshes can survive a replacement until its first draw. ly walks
    // only the current WORLDENTITY_INFO list, in packet order.
    for (const id of client.activeWorldEntityIds) {
        const deck = worlds.getWorldView(id), entity = worlds.getWorldEntity(id);
        if (!deck || !entity?.hasPosition) continue;
        const type = client.worldEntityTypeLoader?.load(deck.configId);
        if (!type) continue;
        decks.set(id, deckProjection(deck, entity, type, worlds.rootBase));
        if (id !== localId && entity.drawMode === 1) checkOverlap = true;
    }
    const local = decks.get(localId);
    const result = {...view, decks};
    const target = sailingCameraTarget(client, localId);
    if (local) {
        const {x, z} = actorPosition(view.local, view.now, view.playerFraction);
        result.localFineX = Math.floor((x + 0.5 - local.view.baseX) * 128);
        result.localFineY = Math.floor((z + 0.5 - local.view.baseY) * 128);
        result.rider = local.project(x + 0.5, z + 0.5);
        if (!target) Object.assign(result, result.rider);
    }
    if (target) {
        // Until the deck transform is available the hull is not a rider position.
        if (!local) result.hidden = true;
        result.x = Math.floor(target.x) / 128;
        result.z = Math.floor(target.z) / 128;
        result.level = 0;
    }
    if (checkOverlap) hideOverlaps(client, result, local);
    return result;
}

// class379.method9596 uses the full heading for entity bounds. Actor tests
// use class584's sixteen precomputed orientations and signed fixed-point shifts.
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
    const x = Math.floor(at.x * 128), z = Math.floor(at.z * 128);
    return {left: x + 1, top: z + 1, right: x + size * 128 - 2, bottom: z + size * 128 - 2};
}

// class275.method7449 intersects segments using a bounded 15-bit slope.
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
    // class584.method13693 rejects distant actors against the original
    // footprint before class88.method3118 insets each side by one fine unit.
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

function hideOverlaps(client, view, local) {
    const actors = [], placed = [], ghosts = [];
    for (const actor of [view.local, ...view.players.values()]) {
        if (actor?.level === view.level && playerDeckId(client, actor) === -1) {
            actors.push(actorBounds(actor, view, 1, view.playerFraction));
        }
    }
    for (const npc of view.npcs.values()) {
        if (npc.level !== view.level || (npc.worldViewId ?? -1) >= 0) continue;
        const type = client.npcEcs.npcTypeLoader?.load(npc.modelType ?? npc.type);
        if (type?.actions?.some(Boolean)) actors.push(actorBounds(npc, view, npc.size ?? 1));
    }
    for (const deck of view.decks.values()) {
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
