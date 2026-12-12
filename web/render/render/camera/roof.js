import { computeRoofPlaneLimit } from "../../../game/roof/RoofVisibility.js";

export function getRenderCullTile(host) {
    return {x: host.playerPosUni[0], y: host.playerPosUni[1]};
}

export function computeFrameRoofPlaneLimit(host, mapManager, input) {
    const cutaway = host.roofCutawayGeometry ? host.roofCutawayTiles : undefined;
    host.roofCutaway.update(mapManager, cutaway);
    if (cutaway !== undefined) return 3;
    return computeRoofPlaneLimit(mapManager, 3, {...input, roofsHidden: host.osrsClient.roofsHidden});
}
