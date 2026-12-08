// The cache addresses messages both by channel line and by a session-wide UID.
const MAX_MESSAGES_PER_TYPE = 100;

export class ChatHistoryStore {
    messagesByType = new Map();
    messagesByUid = new Map();
    nextUid = 1;

    constructor(getClientClock = () => 0, onMessageAdded) {
        this.getClientClock = getClientClock;
        this.onMessageAdded = onMessageAdded;
    }

    addMessage(type, text, sender = "", prefix = "") {
        let messages = this.messagesByType.get(type);
        if (!messages) this.messagesByType.set(type, messages = []);
        const uid = this.nextUid++;
        const message = {uid, type, text, sender, prefix, cycle: this.getClientClock(), timestamp: Date.now()};
        messages.push(message);
        this.messagesByUid.set(uid, message);
        if (messages.length > MAX_MESSAGES_PER_TYPE) this.messagesByUid.delete(messages.shift().uid);
        this.onMessageAdded?.(message);
        return uid;
    }

    getMessagesOfType(type) {
        return this.messagesByType.get(type)?.slice() ?? [];
    }

    getLength(type) {
        return this.messagesByType.get(type)?.length ?? 0;
    }

    getFullByTypeAndLine(type, line) {
        return line >= 0 ? this.messagesByType.get(type)?.at(-line - 1) : undefined;
    }

    getByUid(uid) {
        return this.messagesByUid.get(uid);
    }

    getNextUid(uid) {
        if (!this.messagesByUid.has(uid)) return -1;
        for (const candidate of this.messagesByUid.keys()) {
            if (candidate > uid) return candidate;
        }
        return -1;
    }

    getPrevUid(uid) {
        if (!this.messagesByUid.has(uid)) return -1;
        let previous = -1;
        for (const candidate of this.messagesByUid.keys()) {
            if (candidate === uid) break;
            previous = candidate;
        }
        return previous;
    }
}
