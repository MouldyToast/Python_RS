export function sendInventoryUseOn(socket, payload) {
    if (socket?.readyState !== WebSocket.OPEN) return;
    socket.send(JSON.stringify({type: "inventory_use_on", payload}));
}
