export function sendWalk(socket, tile, ctrl, minimap) {
    socket.send(JSON.stringify({type: "walk", x: tile.x, z: tile.y, ctrl, minimap}));
}

export function sendSetHeading(socket, heading) {
    socket.send(JSON.stringify({type: "set_heading", heading}));
}
