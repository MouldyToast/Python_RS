export function handleInboundUi(client, type, payload) {
    switch (type) {
        case "widget":
            return client.enqueueWidgetWork(() => client.handleWidgetPayload(payload));
        case "inventory":
            return client.enqueueWidgetWork(() => client.applyInventoryUpdate(payload));
        case "chat_filter_settings":
            return client.enqueueWidgetWork(() => client.applyChatFilter(payload));
        case "message_game":
            return client.enqueueWidgetWork(() => client.addGameMessage(payload.text, payload.chatType, payload.from));
    }
}
