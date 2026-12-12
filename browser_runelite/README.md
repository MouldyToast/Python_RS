# Revision 239 RuneLite in the browser

This launcher runs the repository's revision 239 offline RuneLite JAR using CheerpJ 5.0. Python_RS serves the game and cache protocol over TCP on loopback. The browser connects through a local WebSocket bridge. A service worker installs the socket adapter before CheerpJ starts.

## Run from your editor

1. Open `setup_browser_runelite.py` from the repository root and run it once. It uses the extracted revision 239 cache at `.runelite-offline/cache/`. If you keep the cache elsewhere, edit `CACHE_DIR` at the top of the file.
2. Run `main_browser_runelite.py` to start Python_RS and the browser server. Leave the process running.
3. Open [http://127.0.0.1:43600](http://127.0.0.1:43600) in Chrome or Edge.

Setup needs a JDK 11 or newer on PATH and prepares the browser ZIP from the existing cache files.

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

## Bundled client's WebGL integration points

| Bundled RuneLite boundary | What a browser renderer needs |
| --- | --- |
| `loadScene(WorldView, Scene)` and `swapScene(Scene)` | Prepare terrain and scenery by zone and publish the new zone set when the client swaps scenes. The opaque and alpha zone callbacks carry zone coordinates, so use the scene data for the initial upload and keep static buffers resident. |
| `preSceneDraw`, `drawDynamic`, and `drawTemp` | Apply the live camera and world-view projection and consume current model vertices, placement, and orientation. Collect the changes in Java and measure one batched handoff per frame. |
| `draw(int)` and `drawUi` | Preserve the client's UI composition over the 3D viewport. The software `Hooks.draw` path skips its canvas blit when the GPU flag is active, so a replacement callback must account for the interface buffer and its input coordinates. |

The bundled plugin creates a native OpenGL context against an AWT canvas before it registers the callbacks and sets the GPU and Z-buffer flags. A browser implementation needs its own callback and WebGL context. The first render test needs one textured zone and one model moving under the client's live camera. Measure geometry transfer bytes and time, texture uploads after warmup, and draw timing alongside the software baseline.
