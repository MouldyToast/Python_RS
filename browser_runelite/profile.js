export function createProfile() {
    const frameWindows = [];
    const assetFrames = [];
    const mouseToMovementMs = [];
    const regionLoads = [];
    const milestones = [];
    let loginDrawMs;
    let assetCursor = 0;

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

    function recordAssetFrame(frame) {
        assetFrames[assetCursor] = frame;
        assetCursor = (assetCursor + 1) % maxSamples;
    }

    function orderedAssetFrames() {
        return assetFrames.slice(assetCursor).concat(assetFrames.slice(0, assetCursor));
    }

    function summarizeAssets(frames) {
        if (!frames.length) return null;
        const timings = {};
        for (const field of ["sceneToPresentMs", "modelCullingMs", "modelPackingMs", "sceneryModelMs", "npcModelMs",
            "webglModelUploadMs", "zonePackingMs", "textureLoadMs",
            "alphaCommandsMs", "webglZoneUploadMs", "webglTextureUploadMs", "webglSubmitMs"]) {
            const times = frames.map(frame => frame[field]).sort((a, b) => a - b);
            timings[field] = {
                median: times[Math.ceil(times.length * 0.5) - 1],
                p95: times[Math.ceil(times.length * 0.95) - 1],
                max: times[times.length - 1],
            };
        }
        return {
            frames: frames.length,
            timings,
            zonesPacked: frames.reduce((sum, frame) => sum + frame.zonesPacked, 0),
            modelsPacked: frames.reduce((sum, frame) => sum + frame.modelsPacked, 0),
            modelsCulled: frames.reduce((sum, frame) => sum + frame.modelsCulled, 0),
            sceneryModels: frames.reduce((sum, frame) => sum + frame.sceneryModels, 0),
            npcModels: frames.reduce((sum, frame) => sum + frame.npcModels, 0),
            modelBytes: frames.reduce((sum, frame) => sum + frame.modelBytes, 0),
            modelUploadBytes: frames.reduce((sum, frame) => sum + frame.modelUploadBytes, 0),
            textureAttempts: frames.reduce((sum, frame) => sum + frame.textureAttempts, 0),
            textureMisses: frames.reduce((sum, frame) => sum + frame.textureMisses, 0),
        };
    }

    window.runeLiteProfile = {
        report() {
            const assets = orderedAssetFrames();
            return {
                browser: navigator.userAgent,
                devicePixelRatio: window.devicePixelRatio,
                milestones: milestones.map(entry => ({ ...entry })),
                frameWindows: frameWindows.map(entry => ({ ...entry })),
                assetFrames: assets.map(entry => ({ ...entry })),
                assetSummary: summarizeAssets(assets),
                mouseToMovementMs: [...mouseToMovementMs],
                regionLoads: regionLoads.map(entry => ({ ...entry })),
                loginDrawToWorldDrawMs: performance
                    .getEntriesByName("RuneLite: login draw to world draw", "measure")
                    .map(entry => entry.duration),
            };
        },
    };

    return {
        mark,
        recordAssetFrame,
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
            async Java_BrowserProfile_regionLoad(_lib, elapsedMs) {
                record(regionLoads, { atMs: performance.now(), elapsedMs });
            },
        },
    };
}
