export function sendLocInteract(socket, entry, ctrl) {
    socket.send(JSON.stringify({type: "loc_interact", id: entry.targetId, op: entry.actionIndex + 1,
        x: entry.tile.x, z: entry.tile.y, ctrl}));
}

export function sendLocExamine(socket, id) {
    socket.send(JSON.stringify({type: "loc_examine", id}));
}

export function sendNpcOption(socket, index, op, ctrl) {
    socket.send(JSON.stringify({type: "npc_interact", index, op, ctrl}));
}

export function sendNpcExamine(socket, index) {
    socket.send(JSON.stringify({type: "npc_examine", index}));
}

export function sendGroundItemOption(socket, uid, op, ctrl) {
    socket.send(JSON.stringify({type: "obj_interact", uid, op, ctrl}));
}

export function sendGroundItemExamine(socket, uid) {
    socket.send(JSON.stringify({type: "obj_examine", uid}));
}

export function sendPlayerOption(socket, index, op, ctrl) {
    socket.send(JSON.stringify({type: "player_interact", index, op, ctrl}));
}
