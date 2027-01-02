import { parseOutgoingPublicChat, sanitizeChatText } from "../../../common/chat/chatFormatting.js";

export function sendChatFilter(socket, publicMode, privateMode, tradeMode) {
    if (socket?.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({type: "chat_filter", publicMode, privateMode, tradeMode}));
    }
}

export function sendChat(socket, text, messageType, chatType) {
    if (socket?.readyState !== WebSocket.OPEN) return;
    const formatting = parseOutgoingPublicChat(sanitizeChatText(text));
    if (!formatting.text) return;
    socket.send(JSON.stringify({type: "chat", payload: {...formatting, messageType, chatType}}));
}

export function sendInventoryUseOn(socket, payload) {
    if (socket?.readyState !== WebSocket.OPEN) return;
    socket.send(JSON.stringify({type: "inventory_use_on", payload}));
}
