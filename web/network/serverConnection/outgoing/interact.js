export function sendLocInteract(socket, entry, ctrl) {
    socket.send(JSON.stringify({type: "loc_interact", id: entry.targetId, op: entry.actionIndex + 1,
        x: entry.tile.x, z: entry.tile.y, ctrl}));
}

export function sendLocExamine(socket, id) {
    socket.send(JSON.stringify({type: "loc_examine", id}));
}
