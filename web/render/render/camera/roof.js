export function getRenderCullTile(host) {
    return {x: host.playerPosUni[0], y: host.playerPosUni[1]};
}


export function computeFrameRoofPlaneLimit(host, mapManager) {
    host.roofCutaway.update(mapManager, host.roofCutawayGeometry ? host.roofCutawayTiles : undefined);
    return host.roofPlaneLimit ?? 3;
}
