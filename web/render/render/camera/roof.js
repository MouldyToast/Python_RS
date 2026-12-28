import { getLevel } from "../../../game/ecs/PlayerEcs.js";
import { selectRoofCutaway } from "./roofCutaway.js";
import { computeRoofPlaneLimit } from "../../../game/roof/RoofVisibility.js";

export function getPlayerRawPlane(host) {
    const client = host.osrsClient;
    const player = client.renderer?.localPlayer ?? client.getPlayerPosition?.();
    // The root terrain under a moving deck is at sea level.
    return player?.onWorldEntity ? 0 : getLevel(player);
}

export function getRenderCullTile(host) {
    return {x: host.playerPosUni[0], y: host.playerPosUni[1]};
}

export function computeFrameRoofPlaneLimit(host, mapManager, input) {
    const cutaway = selectRoofCutaway(host, input.roofPlayerTile, input.playerRawPlane);
    host.roofCutaway.update(mapManager, cutaway);
    if (cutaway !== undefined) return 3;
    return computeRoofPlaneLimit(mapManager, 3, {...input, roofsHidden: host.osrsClient.roofsHidden});
}
