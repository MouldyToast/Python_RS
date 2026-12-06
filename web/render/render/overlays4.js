import { collectRenderableNpcIds, registerActorTileCandidate } from "./tick.js";
import { actorTileSelectionKey, registerNpcSceneTileCandidatesByPriority } from "./tick2.js";

export function ensureActorTileSelectionForFrame(local, players, npcs, bundles, now) {
    const keys = new Map(), winners = new Map();
    function register(actor, priority) {
        const key = actorTileSelectionKey(actor, now);
        if (key === undefined) return;
        keys.set(actor, key);
        registerActorTileCandidate(winners, key, actor, priority);
    }

    register(local, 5);
    const target = local.combatTargetPlayerIndex >= 0 &&
        players.find(player => player.serverId === local.combatTargetPlayerIndex);
    if (target) register(target, 4);
    const renderable = collectRenderableNpcIds(bundles);
    registerNpcSceneTileCandidatesByPriority(npcs, renderable, 0, 3, register);
    // The observer sends nearby players in ascending server-index order.
    for (const player of players) {
        if (player !== target) register(player, 2);
    }
    registerNpcSceneTileCandidatesByPriority(npcs, renderable, 1, 1, register);
    registerNpcSceneTileCandidatesByPriority(npcs, renderable, 2, 0, register);
    return { keys, winners };
}
