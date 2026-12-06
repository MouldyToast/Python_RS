import { startExactMove } from "../ecs/NpcEcs.js";

export function applyNpcExactMove(ecs, id, move) {
    const actor = ecs.actors.get(id);
    const center = Math.max(1, actor.size ?? 1) * 64;
    startExactMove(actor, {
        fromX: (actor.x + move.startDeltaX) * 128 + center,
        fromZ: (actor.z + move.startDeltaY) * 128 + center,
        toX: (actor.x + move.endDeltaX) * 128 + center,
        toZ: (actor.z + move.endDeltaY) * 128 + center,
        start: move.startCycle, end: Math.max(move.startCycle, move.endCycle),
        rotation: move.direction & 2047,
    });
    actor.steps = [];
    actor.x += move.endDeltaX;
    actor.z += move.endDeltaY;
}
