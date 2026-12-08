// Keep the same per-type history limit as TSPS.
const MAX_MESSAGES_PER_TYPE = 100;

export class ChatHistoryStore {
    messagesByType = new Map();

    addMessage(type, text, sender = "") {
        let messages = this.messagesByType.get(type);
        if (!messages) this.messagesByType.set(type, messages = []);
        messages.push({type, text, sender});
        if (messages.length > MAX_MESSAGES_PER_TYPE) messages.shift();
    }

    getMessagesOfType(type) {
        return this.messagesByType.get(type)?.slice() ?? [];
    }
}
