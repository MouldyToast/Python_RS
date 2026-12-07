const tickListeners = new Set();

export function subscribeTick(callback) {
    tickListeners.add(callback);
    return () => tickListeners.delete(callback);
}

export function notifyTick(tick, time) {
    for (const listener of tickListeners) listener(tick, time);
}
