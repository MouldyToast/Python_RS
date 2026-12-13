export function sendWalk(socket, tile, ctrl) {
    socket.send(JSON.stringify({type: "walk", x: tile.x, z: tile.y, ctrl}));
}

export function sendSetHeading(socket, heading) {
    socket.send(JSON.stringify({type: "set_heading", heading}));
}
