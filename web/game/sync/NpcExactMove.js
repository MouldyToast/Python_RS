import { startExactMove } from "../ecs/NpcEcs.js";

export function applyNpcExactMove(actor, move) {
    const center = Math.max(1, actor.size ?? 1) * 64;
    startExactMove(actor, {
        fromX: (move.tileX + move.startDeltaX) * 128 + center,
        fromZ: (move.tileY + move.startDeltaY) * 128 + center,
        toX: (move.tileX + move.endDeltaX) * 128 + center,
        toZ: (move.tileY + move.endDeltaY) * 128 + center,
        start: move.startCycle, end: Math.max(move.startCycle, move.endCycle),
        rotation: move.direction & 2047,
    });
}
