# Revision 239 RuneLite in the browser

This launcher runs the repository's revision 239 offline RuneLite JAR using CheerpJ 5.0. Python_RS serves the game and cache protocol over TCP on loopback. The browser connects through a local WebSocket bridge. A service worker installs the socket adapter before CheerpJ starts.

## Run from your editor

1. Open `setup_browser_runelite.py` from the repository root and run it once. It uses the extracted revision 239 cache at `.runelite-offline/cache/`. If you keep the cache elsewhere, edit `CACHE_DIR` at the top of the file.
2. Run `main_browser_runelite.py` to start Python_RS and the browser server. Leave the process running.
3. Open [http://127.0.0.1:43600](http://127.0.0.1:43600) in Chrome or Edge.

Setup needs a JDK 11 or newer on PATH and prepares the browser ZIP from the existing cache files.

If the default browser HTTP port is taken or reserved by Windows, the launcher selects a free loopback port. Use the `Open` or `WebGL2` URL printed in the terminal for that run.

Open the Plugins panel and click the plug icon to install from the signed RuneLite 1.12.32 Plugin Hub catalog. Python_RS serves the Hub downloads through the local browser URL. Plugin compatibility depends on the browser runtime, especially for plugins that use desktop native libraries.

Rerun `setup_browser_runelite.py` after updating to the browser Plugin Hub optimisation. The new bootstrap searches the full verified catalog and builds RuneLite rows as they scroll into view.

While typing, the Hub waits for a short pause and searches its keyword index away from Swing's event thread. Results use RuneLite's fuzzy matching and ranking, and visible rows are reused when they still match.

### Plugin Hub benchmark

In one fresh Chromium session per build, open Plugin Hub and type `Bank Memory` while the same 1.12.32 catalog loads. The first request for the result's icon marks the first visible result. The test used revision 239 and cache 2615 in both builds.

| Time to first visible result | Before | After |
| --- | ---: | ---: |
| From opening Plugin Hub | 76.0 s | 7.8 s |
| From receiving the catalog response headers | 70.2 s | 3.2 s |

The page shows the current startup stage and elapsed time. If it stays black, note the stage, whether the cache counter is moving, and any error in the browser console. You can open the plain `Open` URL to check whether the same issue occurs before WebGL2 is enabled.

## Try WebGL2 in Lumbridge

1. After updating `rev239_browser_runelite`, rerun `setup_browser_runelite.py` to rebuild the Java bootstrap. Start `main_browser_runelite.py`.
2. Open [the WebGL2 launcher](http://127.0.0.1:43600/?renderer=webgl2) in Chrome or Edge. The title screen uses the usual RuneLite display. The page reports when WebGL2 takes over after login.
3. At Lumbridge, rotate the camera, watch an NPC animate, click to walk, and open a right-click menu. In DevTools, run `runeLiteRenderer.report()` for the rendered frame and asset counts or any fallback error.

WebGL2 uses RuneLite's unlocked render clock with a 120 FPS target by default. Add `&fps=144` to set a different target, `&fps=0` to remove the client-side limit, or `&fps=50` to use the original clock. The game update interval stays at 20 ms. Browser and display refresh can limit how many rendered frames are visible.

Use [WebGL2 with profiling](http://127.0.0.1:43600/?renderer=webgl2&profile=1) for a comparison against the software baseline. Each browser runs its own RuneLite and GPU context. The game connection carries the same JS5 and game traffic in both modes.

## Build with an OpenRS2 ZIP

From the repository root, install Python 3.11+, the server's Python dependencies, a JDK 11+, and a recent Chromium browser. In particular, the browser launcher uses `websockets` and the server uses `cryptography` for login.

Download [OpenRS2 cache 2615](https://archive.openrs2.org/caches/runescape/2615), including the disk ZIP and XTEA keys JSON. Then run:

```sh
python -m pip install "websockets>=14" cryptography
python -m browser_runelite.build --cache-zip /path/to/disk.zip --xtea /path/to/keys.json
python -m browser_runelite
```

Open [http://127.0.0.1:43600](http://127.0.0.1:43600) and sign in with a local Python_RS account. The build expands the offline JAR already tracked in the repository and downloads ASM to compile a small Java bootstrap. `--asm-jar` accepts a local ASM 9.x JAR. Generated JARs and cache files live under `browser_runelite/assets/`.

The browser downloads CheerpJ from Leaning Technologies at runtime. The Java bootstrap loads the revision 239 cache sectors directly from the local server's ZIP into memory. Cache updates are kept in memory for the active client session. Use [CheerpJ under its applicable licence](https://cheerpj.com/docs/licensing). The cache adapter is specific to the bundled RuneLite JAR. Browser audio, desktop plugins, and inventory dragging still need validation.

## Measure the software renderer on Windows

1. Rerun `setup_browser_runelite.py` to rebuild the bootstrap, then run `main_browser_runelite.py`.
2. Open Chrome or Edge DevTools and start a Performance recording. Navigate to [the profiling URL](http://127.0.0.1:43600/?profile=1), sign in at Lumbridge, and wait for two seconds of stationary gameplay.
3. Keep the tab visible and the viewport and camera fixed. Click a walkable tile from a standstill and let the walk finish. Repeat with the same tiles for later comparisons.
4. Stop and export the trace. In the DevTools Console, run `copy(JSON.stringify(runeLiteProfile.report(), null, 2))` and save the result alongside the trace. Record the graphics renderer reported by `chrome://gpu` or `edge://gpu` and whether the browser cache was cold or warm.

The User Timing markers cover service worker setup, CheerpJ initialization, and Java cache loading. `title-draw`, `login-draw`, and `world-draw` mark observed RuneLite draw completions in the corresponding client states. The login duration starts at the first draw observed in the logging-in state and can be absent if that state completes before a frame is drawn.

Each in-game sample reports the draw completion rate and median, 95th percentile, and maximum frame intervals over approximately two seconds, along with viewport size and camera angles. Input samples time a mouse press accepted by the client to the first draw with a changed local-player position. Use a single walk click from a standstill to associate a sample with that action. Screen presentation and game-server tick timing require their own measurements. The report stays in the page and resets on reload.

With `?renderer=webgl2&profile=1`, the report also includes `assetFrames` and `assetSummary` for the latest 300 rendered world frames. Rerun `setup_browser_runelite.py` to build the Java profiling hooks. Compare a stationary view with a walk into a new region using the same draw settings. In DevTools, run `copy(JSON.stringify(runeLiteProfile.report().assetSummary, null, 2))` for a compact result.

| Measurement | What it includes |
| --- | --- |
| `modelPackingMs` | Packing already-posed dynamic models into the vertex buffer and building their draw commands. Pose calculation occurs upstream of this callback. |
| `modelCullingMs`, `modelsCulled` | Time spent checking posed model bounds and the number entirely outside the viewport. |
| `webglModelUploadMs` | CPU-side time spent uploading the dynamic vertex buffer, included in `webglSubmitMs`. |
| `sceneryModelMs`, `npcModelMs` | Culling and packing time attributed to animated objects and NPCs after RuneLite supplies their posed meshes. The corresponding counts include culled models. |
| `zonePackingMs` | Sizing and packing new or invalidated static scenery zones before WebGL upload. |
| `textureLoadMs` | Time spent in RuneLite's texture provider, with counts for attempts and textures that were unavailable. |
| `webglZoneUploadMs`, `webglTextureUploadMs` | Browser-side preparation and submission of asset uploads. |
| `alphaCommandsMs`, `webglSubmitMs` | Sorting and recording translucent draws, and submitting the completed frame to WebGL. |
| `sceneToPresentMs` | Elapsed time from the first scene callback to frame submission. It overlaps the individual measurements above. |

WebGL timings are CPU-side wall times. GPU completion and time spent posing models before the scene callbacks require separate measurements.

The scene renderer reuses its translucent draw records across frames and keeps the existing back-to-front ordering, including the original order of equal-distance draws.

The browser skips packing a posed model when its bounds fall entirely outside one of the four screen edges. Models that reach the viewport use the same geometry, draw order, and RuneLite UV calculations. Opaque models go straight into an opaque draw range. Texture preparation writes packed RGBA directly for 64- and 128-pixel textures, preserving the existing nearest-neighbour expansion and transparency.

For large dynamic buffers, WebGL2 compares packed vertices with the bytes already on the GPU and uploads changed ranges. It uses a full upload for broad or fragmented changes. Compare `modelBytes` with `modelUploadBytes` in a profiled frame to see how much geometry was transferred to WebGL.

## Browser rendering bridge

| Bundled RuneLite boundary | Browser implementation |
| --- | --- |
| `swapScene`, `drawZoneOpaque`, and `drawZoneAlpha` | The bundled `SceneUploader` packs terrain and scenery into CPU buffers. The backend keeps compatible overlapping zone buffers when the build area shifts. It repacks invalidated zones and loads new zones within a per-frame budget. |
| `preSceneDraw`, `drawDynamic`, and `drawTemp` | RuneLite supplies the current camera and posed models. Java sends the camera, draw ranges and packed dynamic vertices in one call per frame. |
| `draw(int)` | WebGL2 composites RuneLite's interface pixels over the scene and positions the result over the same AWT canvas that receives input. |

`render-bridge.js` defines the backend boundary for textures, packed zone buffers, and frames. Zone vertices use RuneLite's 20-byte format. Dynamic vertices use its 24-byte format. Commands refer to vertex ranges, and the interface arrives as packed ARGB integers. The backend consumes the typed-array views before returning to Java. A WebGPU backend can accept the same data and supply its own shader and projection handling.

WebGL2 checks each static zone's vertex bounds against the four camera edges before sending its draw calls. `runeLiteRenderer.report()` includes `worldDrawCalls` and `culledDrawCalls` for the latest frame. Dynamic models and the order of the remaining draws are preserved.

`runeLiteRenderer.report()` also reports the number of zone buffers carried into the current scene (`zonesReused`) and the number of uploads since the swap (`zones`). Packing and submitting new zones stops after roughly 4 ms or 12 zone builds per frame, whichever comes first. The budget is checked between zones, so an individual expensive zone can exceed it.

While a player approaches a normal region boundary, the server prepares nearby collision data on a worker. The game loop applies the prepared data when the region changes. A distant teleport or crossing that arrives before its data is ready can still load collision synchronously.

The renderer keeps the last displayed world frame while RuneLite is loading and while a new scene is waiting for its first terrain or scenery draws. `runeLiteRenderer.report()` includes `heldWorldFrames` and `lastSceneGapMs`, the elapsed time between the last world frame and the first frame after a scene transition.
With `profile=1`, `runeLiteProfile.report().regionLoads` also measures the time RuneLite spends in its loading state during an in-game crossing.

To compare interface uploads, use `?renderer=webgl2&profile=1` for full uploads and `?renderer=webgl2&profile=1&uiUploads=partial` for the experimental mode. Use the same viewport, camera and route in both runs. The partial mode uploads fewer pixels when changes are local and uses full uploads when the interface changes broadly. The renderer report includes `uiUploadMode`, `uiUploadBytes` for the latest frame, and `totalUiUploadBytes` since launch. Compare the byte totals over equal numbers of frames and use `runeLiteProfile.report()` for frame timing.

The partial mode uses a small Wasm SIMD comparison module. Its source is `ui-diff.wat`. Regenerate it with `wat2wasm browser_runelite/ui-diff.wat -o browser_runelite/ui-diff.wasm`. Browsers without Wasm SIMD use full uploads.

The WebGL2 path targets the top-level world view. It orders translucent geometry by model distance, which can differ from the desktop plugin's per-face ordering. A Chromium fixture verified the bundled shader, textured geometry, moving model vertices, interface compositing, and canvas alignment through CheerpJ. A full Lumbridge login with the revision 239 cache and hardware performance measurements still need local verification.
