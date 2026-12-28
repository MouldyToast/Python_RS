// TSPS widget action payload adapted to the Python_RS native bridge.
let requestId = 0;

export function widgetRequest(mountId) {
    return mountId == null ? {} : {mountId, requestId: ++requestId};
}

export function sendWidgetAction(socket, uid, op, slot = -1, itemId = -1, subOpId = 0, mountId) {
    if (socket?.readyState !== WebSocket.OPEN) return false;
    const action = {type: "widget_action", uid, op, slot, ...widgetRequest(mountId)};
    if (itemId >= 0) action.itemId = itemId;
    if (subOpId >= 1) action.subOpId = subOpId;
    socket.send(JSON.stringify(action));
    return true;
}

export function sendIfTriggerOpLocal(socket, uid, slot, itemId, crc, args) {
    if (socket?.readyState !== WebSocket.OPEN) return;
    socket.send(JSON.stringify({type: "if_script_trigger", uid, slot, itemId, crc: crc >>> 0, args}));
}

export function sendInventoryMove(socket, from, to, sourceItem, targetItem, uid) {
    if (socket?.readyState !== WebSocket.OPEN) return false;
    socket.send(JSON.stringify({type: "inventory_move", uid, from, to, sourceItem, targetItem}));
    return true;
}

export function sendCloseModal(socket) {
    if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({type: "close_modal"}));
}

export function sendResumePauseButton(socket, uid, slot) {
    if (socket?.readyState !== WebSocket.OPEN) return false;
    socket.send(JSON.stringify({type: "resume_pause_button", uid, slot}));
    return true;
}

export function sendResumeNameDialog(socket, name) {
    if (socket?.readyState !== WebSocket.OPEN) return false;
    socket.send(JSON.stringify({type: "resume_namedialog", name}));
    return true;
}
