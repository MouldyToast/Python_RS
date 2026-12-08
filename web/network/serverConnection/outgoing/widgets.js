// TSPS widget action payload adapted to the Python_RS native bridge.
export function sendWidgetAction(socket, uid, op) {
    if (socket?.readyState !== WebSocket.OPEN) return false;
    socket.send(JSON.stringify({type: "widget_action", uid, op}));
    return true;
}
