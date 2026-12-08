import { getMinimapMaps } from "../../widgets/gl/MinimapRenderer.js";
import { actorPosition } from "../../scene_actor.js";

// The installed terrain square owns its worker-produced minimap resources.
export function registerMinimapData(square, mapData) {
    if (mapData.minimapBlobs) square.minimapBlobs = mapData.minimapBlobs;
    if (mapData.minimapIcons) square.minimapIcons = mapData.minimapIcons;
}

function getMinimapDots(client, position, level, players, npcEcs, now) {
    const dots = [];
    const nearby = (x, z) => Math.abs(x - position.x) < 58 && Math.abs(z - position.z) < 58;
    const context = client.cs2Vm?.context;
    const name = actor => actor.name?.replace(/<[^>]*>/g, "").trim().toLowerCase();
    const friends = new Set(context?.friendList?.map(name));
    const friendsChat = new Set(context?.clanMembers?.map(name));
    const clan = new Set([...(context?.clanSettings?.memberNames ?? []), ...(context?.clanChannel?.userNames ?? [])]
        .map(value => name({name: value})));
    for (const player of players.values()) {
        if (player.level !== level || player.hidden) continue;
        const {x, z} = actorPosition(player, now);
        if (!nearby(x, z)) continue;
        const username = name(player);
        const frame = username && friends.has(username) ? 3 :
            position.team && position.team === player.team ? 4 :
            username && friendsChat.has(username) ? 5 : username && clan.has(username) ? 6 : 2;
        dots.push({x: x + 0.5, z: z + 0.5, frame});
    }
    for (const npc of npcEcs.actors.values()) {
        if (npc.level !== level || (npc.worldViewId ?? -1) >= 0 || !nearby(npc.x, npc.z)) continue;
        const type = npcEcs.npcTypeLoader?.load(npc.type);
        if (!type?.drawMapDot || !type.isInteractable) continue;
        const {x, z} = actorPosition(npc, now);
        const center = (npc.size ?? 1) / 2;
        dots.push({x: x + center, z: z + center, frame: 1});
    }
    for (const {tile} of client.groundItems.getAllStacks()) {
        if (tile.level !== level || !nearby(tile.x, tile.y)) continue;
        dots.push({x: tile.x + 0.5, z: tile.y + 0.5, frame: 0});
    }
    return dots;
}

export function publishMinimapView(renderer, squares, position, level, angle, players, npcEcs, now, instanceMap) {
    const client = renderer.osrsClient;
    if (!client) return;
    const maps = getMinimapMaps(squares, position.x, position.z, instanceMap);
    const dots = getMinimapDots(client, position, level, players, npcEcs, now);
    const signature = [Math.round(position.x * 16), Math.round(position.z * 16), level, angle];
    for (const {x, z, frame} of dots) signature.push(Math.round(x * 8), Math.round(z * 8), frame);
    const previous = renderer.minimapView;
    if (previous && signature.length === previous.signature.length &&
        signature.every((value, i) => value === previous.signature[i]) &&
        maps.length === previous.maps.length && maps.every((map, i) => map === previous.maps[i])) return;
    renderer.minimapView = {x: position.x, z: position.z, level, angle, maps, dots, signature};
    if (client.widgetManager?.rootInterface === 161) client.onWidgetRender?.();
}
