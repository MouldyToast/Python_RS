export function createProfile() {
    const frameWindows = [];
    const mouseToMovementMs = [];
    const milestones = [];
    let loginDrawMs;

    function mark(name) {
        const { startTime: atMs } = performance.mark("RuneLite: " + name);
        milestones.push({ name, atMs });
        if (name === "title-draw") {
            loginDrawMs = undefined;
        } else if (name === "login-draw") {
            loginDrawMs = atMs;
        } else if (name === "world-draw" && loginDrawMs !== undefined) {
            performance.measure("RuneLite: login draw to world draw", {
                start: loginDrawMs, end: atMs,
            });
            loginDrawMs = undefined;
        }
    }

    const maxSamples = 300;
    function record(samples, value) {
        samples.push(value);
        if (samples.length > maxSamples) samples.shift();
    }

    window.runeLiteProfile = {
        report() {
            return {
                browser: navigator.userAgent,
                devicePixelRatio: window.devicePixelRatio,
                milestones: milestones.map(entry => ({ ...entry })),
                frameWindows: frameWindows.map(entry => ({ ...entry })),
                mouseToMovementMs: [...mouseToMovementMs],
                loginDrawToWorldDrawMs: performance
                    .getEntriesByName("RuneLite: login draw to world draw", "measure")
                    .map(entry => entry.duration),
            };
        },
    };

    return {
        mark,
        natives: {
            async Java_BrowserProfile_mark(_lib, name) {
                mark(name);
            },
            async Java_BrowserProfile_frameWindow(
                _lib, frames, elapsedMs, medianMs, p95Ms, maxMs,
                viewportWidth, viewportHeight, yaw, pitch,
            ) {
                record(frameWindows, {
                    atMs: performance.now(), frames, fps: 1_000 * frames / elapsedMs,
                    medianMs, p95Ms, maxMs, viewportWidth, viewportHeight, yaw, pitch,
                });
            },
            async Java_BrowserProfile_mouseToMovement(_lib, elapsedMs) {
                record(mouseToMovementMs, elapsedMs);
            },
        },
    };
}
