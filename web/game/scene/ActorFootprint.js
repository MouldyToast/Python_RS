import { isForcedMovementActive } from "../ecs/PlayerEcs.js";

function sizeFootprint(size) {
    return Math.floor(0.4 * size * 128);
}

export const PLAYER_FOOTPRINT = sizeFootprint(1);

// client.ca calls cz.getFootprintSize, which returns the appearance size
// even when forced movement suppresses the standing footprint in cz.bw.
export function playerCameraFootprint(actor, npcTypeLoader) {
    const id = actor.npcTransformationId;
    return id >= 0 ? sizeFootprint(npcTypeLoader?.load(id)?.size ?? 1) : PLAYER_FOOTPRINT;
}

export function footprintHalf(footprint) {
    return Math.min(255, Math.max(0, footprint | 0) >> 1);
}

export function playerFootprint(actor, now) {
    return isForcedMovementActive(actor, now) ? 0 : PLAYER_FOOTPRINT;
}

export function npcFootprint(actor) {
    if (actor.glide) return 0;
    return actor.footprintSize >= 0 ? actor.footprintSize : sizeFootprint(Math.max(1, actor.size));
}
