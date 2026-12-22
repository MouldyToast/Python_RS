import { widgetRequest } from "./widgets.js";

export function sendWidgetDrag(socket, sourceWidgetId, sourceSlot, sourceItemId,
                               targetWidgetId, targetSlot, targetItemId, mountId) {
    if (socket?.readyState !== WebSocket.OPEN || mountId == null) return;
    socket.send(JSON.stringify({type: "widget_drag", sourceWidgetId, sourceSlot, sourceItemId,
        targetWidgetId, targetSlot, targetItemId, ...widgetRequest(mountId)}));
}

export function sendResumeCountDialog(socket, amount, promptId) {
    if (socket?.readyState !== WebSocket.OPEN || promptId == null) return;
    socket.send(JSON.stringify({type: "resume_countdialog", amount, promptId}));
}
