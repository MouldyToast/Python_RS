import { actorPosition } from "../../scene_actor.js";
import { getActorTileSelectionKey } from "./tick.js";

export function actorTileSelectionKey(actor, now) {
    const point = actorPosition(actor, now);
    const x = Math.trunc(point.x * 128 + 64);
    const z = Math.trunc(point.z * 128 + 64);
    if ((x & 127) === 64 && (z & 127) === 64) {
        return getActorTileSelectionKey(x >> 7, z >> 7, actor.level);
    }
}

export function registerNpcSceneTileCandidatesByPriority(npcs, renderable, drawPriority, priority, register) {
    for (const npc of npcs.values()) {
        if (npc.size === 1 && (npc.drawPriority ?? 1) === drawPriority && renderable.has(npc.id)) {
            register(npc, priority);
        }
    }
}

function winsSceneTile(selection, actor) {
    const key = selection.keys.get(actor);
    return key === undefined || selection.winners.get(key)?.actor === actor;
}

export function shouldRenderNpcFromMap(selection, npc) {
    return winsSceneTile(selection, npc);
}

export function shouldRenderPlayerIndex(selection, player) {
    return winsSceneTile(selection, player);
}
