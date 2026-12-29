// The root and each deck have independent fine-coordinate origins. Keep
// class476.method11430's float matrix out of the continuous 3D transform.
import { placeWorldEntities, playerDeckId } from "../../render/render/worldEntityPlacement.js";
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

export function minimapWorlds(client, view) {
    const worlds = client.worldViewManager;
    const placements = view.placements ?? placeWorldEntities(client, view);
    if (!placements) return view;
    const decks = new Map();
    const localId = playerDeckId(client, view.local);
    // Dot lists belong to a single widget paint, even on a repeated frame.
    for (const [id, {view, entity, type, hidden}] of placements) {
        const deck = deckProjection(view, entity, type, worlds.rootBase);
        deck.hidden = hidden;
        decks.set(id, deck);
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
    return result;
}
