import { addHitSplatOsrs } from "./overlays2.js";
import { drawHealthBar } from "../../ui/devoverlay/HealthBarOverlay.js";
import { drawHitsplat } from "../../ui/devoverlay/HitsplatOverlay.js";
import { collectRenderableNpcIds, registerActorTileCandidate } from "./tick.js";
import { actorTileSelectionKey, registerNpcSceneTileCandidatesByPriority } from "./tick2.js";

export function registerWorldSpotAnimation(gfx, event, cycle) {
    gfx.spawnAtTile(event, cycle);
}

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

// Combat state belongs to one spawn. Subsequent snapshots share its active slots.
export function registerHitsplat(actor, hit, cycle) {
    const state = actor.combatOverlays ??= {hits: Array(4), cursor: 0, bars: new Map()};
    addHitSplatOsrs(state, hit, cycle);
}

export function registerNpcHealthBarUpdate(actor, bar, cycle) {
    const state = actor.combatOverlays ??= {hits: Array(4), cursor: 0, bars: new Map()};
    const start = cycle + bar.delayCycles;
    state.bars.set(bar.id, {...bar, start, end: start + 300});
}

export function drawNpcCombatOverlays(draw, actor, cycle, project, height) {
    const state = actor.combatOverlays;
    if (!state) return;
    let barOffset = 0;
    for (const [id, bar] of state.bars) {
        if (cycle >= bar.end) { state.bars.delete(id); continue; }
        if (cycle < bar.start) continue;
        const point = project(height);
        if (point) drawHealthBar(draw, bar, cycle, point[0], point[1] - 4 - barOffset);
        barOffset += 7;
    }
    state.hits.forEach((hit, slot) => {
        if (cycle >= hit.end) { delete state.hits[slot]; return; }
        if (cycle < hit.start) return;
        const point = project(height / 2);
        if (point) drawHitsplat(draw, hit, slot, ...point);
    });
    return barOffset ? barOffset - 2 : undefined;
}
