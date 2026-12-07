// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
import { EVENT_CLASSES } from "../../api/events/index.js";
export class EventBus {
    handlers = new Map();
    profiling = false;
    timings = new Map();
    register(subscriber) {
        let prototype = subscriber;
        while(prototype && prototype !== Object.prototype) {
            for (const name of Object.getOwnPropertyNames(prototype)) {
                if (!name.startsWith("on") || name === "on") continue;
                const eventName = name.slice(2);
                const EventCtor = EVENT_CLASSES[eventName];
                if (!EventCtor) continue;
                const handler = subscriber[name];
                if (typeof handler !== "function") continue;
                const priority = this.priorityOf(subscriber, name);
                this.add(EventCtor, {
                    handler: handler.bind(subscriber),
                    priority,
                    subscriber
                });
            }
            prototype = Object.getPrototypeOf(prototype);
        }
    }
    unregister(subscriber) {
        for (const [eventClass, entries] of this.handlers) {
            const remaining = entries.filter((entry) => entry.subscriber !== subscriber);
            if (remaining.length === 0) this.handlers.delete(eventClass);
            else this.handlers.set(eventClass, remaining);
        }
    }
    subscribe(eventClass, handler, priority = 0) {
        const entry = {
            handler: handler,
            priority,
            subscriber: undefined
        };
        this.add(eventClass, entry);
        return () => {
            const entries = this.handlers.get(eventClass);
            if (!entries) return;
            const index = entries.indexOf(entry);
            if (index >= 0) entries.splice(index, 1);
        };
    }
    post(event) {
        const entries = this.handlers.get(event.constructor);
        if (!entries || entries.length === 0) return;
        for (const entry of entries.slice()) {
            const start = this.profiling ? performance.now() : 0;
            try {
                entry.handler(event);
            } catch (error) {
                const name = entry.subscriber && entry.subscriber.constructor ? entry.subscriber.constructor.name : "subscriber";
                console.error(`[EventBus] ${name} threw handling ${event.constructor.name}`, error);
            }
            if (this.profiling) {
                const key = event.constructor.name;
                this.timings.set(key, (this.timings.get(key) ?? 0) + (performance.now() - start));
            }
        }
    }
    hasSubscribers(eventClass) {
        const entries = this.handlers.get(eventClass);
        return entries !== undefined && entries.length > 0;
    }
    getTimings() {
        return this.timings;
    }
    setProfiling(enabled) {
        this.profiling = enabled;
        if (!enabled) this.timings.clear();
    }
    add(eventClass, entry) {
        const entries = this.handlers.get(eventClass);
        if (!entries) {
            this.handlers.set(eventClass, [
                entry
            ]);
            return;
        }
        entries.push(entry);
        entries.sort((a, b) => b.priority - a.priority);
    }
    priorityOf(subscriber, methodName) {
        const config = subscriber.constructor.subscribe;
        const priority = config?.[methodName]?.priority;
        return typeof priority === "number" ? priority : 0;
    }
}
