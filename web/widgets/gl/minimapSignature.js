// Redraw inputs and cadence from TSPS widgets/gl/minimapSignature.ts.
import { hintArrow } from "../../game/HintArrow.js";
import { actorPosition } from "../../scene_actor.js";

export const MINIMAP_REFRESH_MS = 200;
export const MINIMAP_DOTS_MS = 100;

const mix = (hash, value) => Math.imul(hash ^ (value | 0), 0x01000193);

export function minimapSignature(client, view) {
    if (hintArrow.type !== 0 || view.local?.onWorldEntity || (view.local?.worldViewId ?? -1) >= 0) return NaN;
    const destination = client.clientState.destination;
    let hash = 0x811c9dc5;
    for (const value of [view.x * 128, view.z * 128, view.level, view.hidden,
        view.angle * 16384, client.minimapZoom * 1024,
        destination?.x ?? -1, destination?.y ?? -1, destination?.level ?? -1]) {
        hash = mix(hash, value);
    }
    for (const id of client.activeWorldEntityIds ?? []) {
        const entity = client.worldViewManager.getWorldEntity(id);
        if (!entity?.hasPosition) continue;
        const {x, z, orientation} = entity.position;
        hash = mix(mix(mix(mix(mix(hash, id), entity.configId), x), z), orientation);
    }
    for (const {tile, worldViewId = -1} of client.groundItems.getAllStacks()) {
        if (worldViewId < 0 && tile.level !== view.level) continue;
        hash = mix(hash, worldViewId);
        hash = mix(mix(hash, tile.x), tile.y);
    }
    return hash >>> 0;
}

export function minimapDotsSignature(view) {
    let hash = 0x811c9dc5;
    for (const [id, player] of view.players) {
        if (player.hidden || player.level !== view.level && !player.onWorldEntity && (player.worldViewId ?? -1) < 0) continue;
        const {x, z} = actorPosition(player, view.now, view.playerFraction);
        hash = mix(mix(mix(hash, id), x * 128), z * 128);
    }
    for (const [id, npc] of view.npcs) {
        if (npc.level !== view.level && (npc.worldViewId ?? -1) < 0) continue;
        const {x, z} = actorPosition(npc, view.now);
        hash = mix(mix(mix(mix(hash, id), x * 128), z * 128), npc.modelType ?? npc.type);
    }
    return hash >>> 0;
}
