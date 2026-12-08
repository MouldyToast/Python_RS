export function sendWalk(socket, tile, ctrl) {
    socket.send(JSON.stringify({type: "walk", x: tile.x, z: tile.y, ctrl}));
}
