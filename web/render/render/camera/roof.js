import { selectRoofCutaway } from "./roofCutaway.js";
import { computeRoofPlaneLimit } from "../../../game/roof/RoofVisibility.js";

export function getRenderCullTile(host) {
    return {x: host.playerPosUni[0], y: host.playerPosUni[1]};
}

export function computeFrameRoofPlaneLimit(host, mapManager, input) {
    const cutaway = selectRoofCutaway(host, input.roofPlayerTile, input.playerRawPlane);
    host.roofCutaway.update(mapManager, cutaway);
    if (cutaway !== undefined) return 3;
    return computeRoofPlaneLimit(mapManager, 3, {...input, roofsHidden: host.osrsClient.roofsHidden});
}
