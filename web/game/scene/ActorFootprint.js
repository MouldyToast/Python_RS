import { isForcedMovementActive } from "../ecs/PlayerEcs.js";

export const PLAYER_FOOTPRINT = (0.4 * 128) | 0;

export function footprintHalf(footprint) {
    return Math.min(255, Math.max(0, footprint | 0) >> 1);
}

export function playerFootprint(actor, now) {
    return isForcedMovementActive(actor, now) ? 0 : PLAYER_FOOTPRINT;
}

export function npcFootprint(actor, type) {
    if (actor.exactMove) return 0;
    return type.footprintSize >= 0 ? type.footprintSize : Math.floor(0.4 * Math.max(1, type.size) * 128);
}
