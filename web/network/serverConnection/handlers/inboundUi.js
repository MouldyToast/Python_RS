export function handleInboundUi(client, type, payload) {
    switch (type) {
        case "run_weight":
            return client.enqueueWidgetWork(() => {
                client.playerWeight = payload.kg;
                client.widgetTransmitProcessor?.markMiscTransmit();
            });
        case "run_energy":
            return client.enqueueWidgetWork(() => {
                client.runEnergyUnits = Math.min(10000, payload.units);
                client.widgetTransmitProcessor?.markMiscTransmit();
            });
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
