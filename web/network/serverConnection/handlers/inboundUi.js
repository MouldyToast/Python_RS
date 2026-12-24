import { markMiscTransmit } from "../../../game/TransmitCycles.js";

export function handleInboundUi(client, type, payload) {
    switch (type) {
        case "run_weight":
            return client.enqueueWidgetWork(() => {
                client.playerWeight = payload.kg;
                markMiscTransmit(client.transmitCycles);
            });
        case "run_energy":
            return client.enqueueWidgetWork(() => {
                client.runEnergyUnits = Math.min(10000, payload.units);
                markMiscTransmit(client.transmitCycles);
            });
        case "widget": {
            // Standalone scripts stay separate, but a draw must not split the
            // server's ordered widget packets while JS5 resolves their scripts.
            const work = client.enqueueWidgetWork(() => client.handleWidgetPayload(payload));
            client.pendingWidgetPacket = work;
            const finish = () => {
                if (client.pendingWidgetPacket === work) client.pendingWidgetPacket = undefined;
            };
            work.then(finish, finish);
            return work;
        }
        case "inventory":
            return client.enqueueWidgetWork(() => client.applyInventoryUpdate(payload));
        case "chat_filter_settings":
            return client.enqueueWidgetWork(() => client.applyChatFilter(payload));
        case "message_game":
            return client.enqueueWidgetWork(() => client.addGameMessage(payload.text, payload.chatType, payload.from));
    }
}
