// TSPS widget action payload adapted to the Python_RS native bridge.
export function sendWidgetAction(socket, uid, op, slot = -1, itemId = -1) {
    if (socket?.readyState !== WebSocket.OPEN) return false;
    const action = {type: "widget_action", uid, op, slot};
    if (itemId >= 0) action.itemId = itemId;
    socket.send(JSON.stringify(action));
    return true;
}
