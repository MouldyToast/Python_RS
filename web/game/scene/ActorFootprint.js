import { isForcedMovementActive } from "../ecs/PlayerEcs.js";

export const PLAYER_FOOTPRINT = (0.4 * 128) | 0;

export function footprintHalf(footprint) {
    return Math.min(255, Math.max(0, footprint | 0) >> 1);
}

export function playerFootprint(actor, now) {
    return isForcedMovementActive(actor, now) ? 0 : PLAYER_FOOTPRINT;
}

export function npcFootprint(actor) {
    if (actor.glide) return 0;
    return actor.footprintSize >= 0 ? actor.footprintSize : Math.floor(0.4 * Math.max(1, actor.size) * 128);
}
