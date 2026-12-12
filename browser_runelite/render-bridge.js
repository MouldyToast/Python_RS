// Java calls synchronously with client-owned arrays. Consume or copy them before returning.
export function createRenderBridge(backend, status, recordAssetFrame) {
    const prefix = "Java_net_runelite_client_plugins_gpu_BrowserScene_";
    let failure;
    let scene;
    let lastWorldFrame;
    let lastWorldScene;
    let holdingWorld = false;
    let webglZoneUploadMs = 0;
    let webglTextureUploadMs = 0;
    const stats = { frames: 0, worldFrames: 0, zones: 0, zonesReused: 0, textures: 0, modelBytes: 0, uiBytes: 0,
        heldWorldFrames: 0, lastSceneGapMs: null };

    function fail(error) {
        if (failure) return;
        failure = error.message || String(error);
        status.textContent = "Using software rendering. " + failure;
        backend.hide();
        console.error(error);
    }

    function run(action) {
        if (failure) return false;
        try {
            action();
            return true;
        } catch (error) {
            fail(error);
            return false;
        }
    }

    function selectScene(id, remaps) {
        if (scene === id) return;
        scene = id;
        stats.zones = 0;
        stats.zonesReused = backend.replaceScene(remaps);
    }

    window.runeLiteRenderer = {
        report: () => ({ ...stats, ...backend.report?.(), scene, backend: backend.name, failure }),
    };

    async function present(_lib, info, view, commands, commandWords, models, modelWords, pixels, timings) {
        return run(() => {
            const [sceneId, width, height, x, y, viewportX, viewportY, viewportWidth, viewportHeight,
                sky, overlay, tick, hasView, drawDistance, loading, waitingForZones] = info;
            selectScene(sceneId);
            const incomplete = hasView ? waitingForZones && sceneId !== lastWorldScene : loading;
            if (incomplete && lastWorldFrame !== undefined) {
                // Leaving the canvas untouched keeps the last composited image on screen.
                holdingWorld = true;
                stats.heldWorldFrames++;
                stats.modelBytes = stats.uiBytes = 0;
                return;
            }
            const profileFrame = timings && recordAssetFrame && hasView;
            const started = profileFrame ? performance.now() : 0;
            const webglModelUploadMs = backend.draw({
                width, height, x, y, viewportX, viewportY, viewportWidth, viewportHeight,
                sky, overlay, tick, hasView, drawDistance,
                profile: profileFrame,
                projection: view.subarray(0, 16),
                camera: view.subarray(16, 19),
                brightness: view[19],
                // Each command is [buffer id (-1 for dynamic), alpha, base X, base Z, first vertex, count].
                commands: commands.subarray(0, commandWords),
                models: models.subarray(0, modelWords),
                ui: pixels.subarray(0, width * height),
            });
            const now = hasView ? performance.now() : undefined;
            if (hasView && lastWorldFrame !== undefined && (holdingWorld || sceneId !== lastWorldScene)) {
                stats.lastSceneGapMs = now - lastWorldFrame;
            }
            lastWorldFrame = now;
            lastWorldScene = hasView ? sceneId : undefined;
            holdingWorld = false;
            if (profileFrame) {
                const webglSubmitMs = now - started;
                const [sceneToPresentMs, zonePackingMs, modelPackingMs, textureLoadMs, alphaCommandsMs,
                    zonesPacked, modelsPacked, textureAttempts, textureMisses, modelCullingMs = 0, modelsCulled = 0,
                    sceneryModelMs = 0, npcModelMs = 0, sceneryModels = 0, npcModels = 0] = timings;
                recordAssetFrame({
                    atMs: now, sceneId, sceneToPresentMs, zonePackingMs, modelPackingMs,
                    textureLoadMs, alphaCommandsMs, zonesPacked, modelsPacked, textureAttempts, textureMisses,
                    modelCullingMs, modelsCulled, webglModelUploadMs,
                    sceneryModelMs, npcModelMs, sceneryModels, npcModels,
                    webglZoneUploadMs, webglTextureUploadMs, webglSubmitMs, modelBytes: modelWords * 4,
                    modelUploadBytes: backend.modelUploadBytes?.() ?? modelWords * 4,
                });
            }
            webglZoneUploadMs = webglTextureUploadMs = 0;
            stats.frames++;
            if (hasView && stats.worldFrames++ === 0) {
                status.textContent = "Revision 239. WebGL2 rendering active.";
            }
            stats.modelBytes = modelWords * 4;
            stats.uiBytes = width * height * 4;
        });
    }

    return {
        [prefix + "configure"]: async (_lib, vertex, fragment, hsl) =>
            run(() => backend.configure({ vertex, fragment, hsl })),
        [prefix + "resetTextures"]: async () => run(() => {
            stats.textures = 0;
            backend.replaceTextures();
        }),
        [prefix + "texture"]: async (_lib, layer, size, u, v, pixels) => run(() => {
            const started = recordAssetFrame ? performance.now() : 0;
            backend.uploadTexture(layer, size, u, v, pixels.subarray(0, size * size));
            if (recordAssetFrame) webglTextureUploadMs += performance.now() - started;
            stats.textures++;
        }),
        [prefix + "swapZones"]: async (_lib, sceneId, remaps, words) =>
            run(() => selectScene(sceneId, remaps.subarray(0, words))),
        [prefix + "uploadZone"]: async (_lib, sceneId, id, opaque, opaqueWords, alpha, alphaWords) => run(() => {
            selectScene(sceneId);
            const started = recordAssetFrame ? performance.now() : 0;
            backend.uploadZone(id, opaque.subarray(0, opaqueWords), alpha.subarray(0, alphaWords));
            if (recordAssetFrame) webglZoneUploadMs += performance.now() - started;
            stats.zones++;
        }),
        [prefix + "present"]: present,
        [prefix + "presentProfiled"]: present,
    };
}
