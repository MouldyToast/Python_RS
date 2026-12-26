export function finishBuild(steps) {
    let step = steps.next();
    while (!step.done) step = steps.next();
    return step.value;
}

/** Keep intermediate geometry private while the worker handles cancellation. */
export class BuildSteps {
    constructor(signal) {
        this.signal = signal;
    }

    async run(steps) {
        let deadline = performance.now() + 8;
        try {
            for (;;) {
                this.signal?.throwIfAborted();
                const next = steps.next();
                // Archive-backed construction yields asynchronously. Keep synchronous
                // geometry steps free of a microtask per yield.
                const step = next.then ? await next : next;
                this.signal?.throwIfAborted();
                if (step.done) return step.value;
                if (performance.now() >= deadline) {
                    await new Promise(resolve => {
                        const channel = new MessageChannel();
                        channel.port1.onmessage = () => {
                            channel.port1.close();
                            channel.port2.close();
                            resolve();
                        };
                        channel.port2.postMessage(null);
                    });
                    deadline = performance.now() + 8;
                }
            }
        } finally {
            const closed = steps.return();
            if (closed.then) await closed;
        }
    }
}
