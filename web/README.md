# Python_RS browser client

The standalone page signs in to Python_RS and renders the world in a WebGL canvas that fills the available browser viewport. It uses the native login and movement packets. With browser mode enabled, the same Python process publishes the session position when the native tick finishes.

## Run locally

Run the browser launcher from the Python_RS repository root, alongside `main.py`. Follow the [cache setup instructions](../README.md#game-cache) first.

Use the same Python environment you normally run Python_RS with. Stop any previous Python_RS process using port 43594 and any older browser service using port 8080 before starting browser mode.

```powershell
python -m pip install "websockets>=15,<17"
python -m web --browser-port 8080
```

On first launch, Python_RS downloads the configured OpenRS2 disk cache and validates it before starting the server. The browser endpoint opens after the game server starts. Browser workers build map squares and animation assets on demand from cache groups.

### Updating the cache snapshot

The active client revision, OpenRS2 cache ID, and reference hashes live in `web/game-cache.json`.
When upgrading revisions, compare RuneLite’s latest [regions.txt](https://github.com/runelite/runelite/blob/master/runelite-client/src/main/resources/net/runelite/client/plugins/gpu/regions/regions.txt) with the importer’s pin. Follow the [map area update steps](../docs/Python_RS-Hide-Unrelated-Maps.md#updating-the-list).
Extract the new disk cache and generate the replacement JSON from the repository root.

```powershell
python -m web.cache_transport --cache "C:\path\to\new-cache" --cache-id <OPENRS2_ID> --revision <REVISION>
```

Save the output to `web/game-cache.json` and refresh `data/osrs-dumps` and the snapshot-specific catalogues in `data/definitions` to match the archive.
The command defaults to the active client revision. A new protocol revision also requires
porting and verifying packet and cache formats. For cache-backed tests, the suite looks for `main_file_cache.dat2` in the
repository's `cache/`, then `DATA_DIR/cache` for existing installations. Set `PYTHON_RS_TEST_CACHE` to override these locations.
The integration suite uses Node.js, Pillow and Playwright with Chromium.
Set `PYTHON_RS_CHROMIUM` to use an existing browser executable.

```powershell
python -m pip install playwright pillow
python -m playwright install chromium
python -m unittest discover -s tests -v
```


Python serves browser asset requests on two threads by default. With free-threaded Python 3.15 on Windows, install the dependencies for that interpreter and launch with:

```powershell
py -V:3.15t -m pip install "websockets>=15,<17"
py -V:3.15t -m web
```

Pass `--asset-workers 1` for serial delivery and `--profile-assets` to log Python queue and worker times in milliseconds.

Open [http://localhost:8080](http://localhost:8080) and sign in with a test account. Click the ground to move. Ctrl-click sends the native movement modifier, which temporarily inverts the server’s run mode. The browser sends a tile and the avatar only moves when Python_RS reports a new position. Close or reload the page to end the browser session.

**Hide unrelated maps** is on by default, including when the GPU plugin is disabled. To see neighbouring dungeons, open Configuration, enable **GPU**, open its settings and untick **Hide unrelated maps**. Turning GPU off restores the client default. The filter affects terrain, scenery and ground items, including clicks. Actors, the minimap, instance templates and boat decks keep their existing behaviour.

Browser mode reads scene data from the same cache as the native server. It builds your current square and nearby squares on demand and fetches new neighbors as the server confirms crossings. The browser can reuse terrain geometry from IndexedDB.

Nearby players appear according to the native `PLAYER_INFO` observer set. NPCs use the native `NPC_INFO` observer set and cache model geometry with NPC-specific recolors. NPCs use cache-defined idle, walk and run animations when the cache provides supported movement tracks. The worker prepares poses on demand and the renderer interpolates between confirmed tick positions and animation poses. NPCs display their base models while animations load or if a sequence is unavailable. Interactions and combat feedback are still pending. The local avatar and nearby players use the server's default identity kit geometry. The local avatar, nearby players, and NPCs share one render clock for interpolation between server-confirmed tiles. The default player model plays cache sequences 808 (idle), 819 (walk), and 824 (run). The browser chooses the gait from the distance between server-confirmed tiles. With reduced motion enabled it draws a static pose. Worn equipment and weapon-specific movement sequences are pending. The perspective camera follows the avatar. Middle-drag to orbit and tilt, scroll to zoom, and left-click terrain to walk. Tile picking uses the current camera. Actors turn toward their movement. Reduced-motion settings use immediate steps. The browser streams neighboring squares on demand and releases terrain buffers outside the new view. Heights are sampled from both sides of a loaded edge. Clicks work on terrain that has loaded.

To pre-export map squares, install Node.js 22 or newer and run the offline command after the first launch. No npm packages are needed.

```sh
python -m web.export_scene --output web-assets --square 50,50
```

Repeat `--square` for more squares. The command defaults to `50,50`. It uses the browser render worker's cache loaders and writes hashed square files with a manifest. Pass `--scene-dir web-assets` when starting the browser server with the cache attached.

The preview uses cache heights, floor colors and terrain textures. Floor underlays blend across neighbouring tiles and map squares. Floor overlays use cached shapes and rotations. Older pre-exported scenes still load with their original floor colours. Animated water, advanced model texture projections and terrain contouring remain separate work.

Offline scene export remains available for development. Start `python -m web --cache PATH --scene-dir EXPORT_PATH` to use pre-exported map squares with cache-backed login and actor assets. The title screen requires the binary, sprite, and font indices from the configured cache. Source cache assets and generated scene files are excluded from this ZIP. Unsupported model formats can leave individual objects unavailable.

## Sidebar plugins

The sidebar appears when the title screen is ready. Configuration exposes client settings and plugin controls, and Notes saves locally. `Ctrl+F11` collapses or restores the whole sidebar. `Ctrl+F12` closes or reopens the last plugin panel.

Plugins use the shared `ClientToolbar`. Register a `NavigationButton` in `startUp()` and remove the same button in `shutDown()`. Its `panel` factory returns a DOM `element` and can return a `dispose` callback to clean up panel subscriptions. Plugin state lives across login transitions. The sidebar uses TSPS's dock and overlay breakpoints and resizes the existing game canvas.

The sidebar follows TSPS commit `50f1ef12f`. `OsrsClient` starts the RuneLite runtime, `GameContainer` watches game state and responsive gameframe changes, and `Sidebar` subscribes to the toolbar, panel state, and sidebar settings. Run `python -m tools.profile_sidebar --cache PATH --chromium CHROMIUM` to verify the title-to-world lifecycle, docking, keyboard and pointer controls, configuration, and device emulation in Chromium.

## Development milestones

| Milestone | Work | Acceptance check |
| --- | --- | --- |
| Standalone login | Serve the page, authenticate using the existing server, and enter the world. | Chromium signs in, resizes the game viewport, disconnects on reload, rejects a wrong password, and can sign back in. |
| Load game assets | Python serves the configured cache groups and the browser builds terrain and static models square by square. | The page can build the square containing Lumbridge (50, 50) from cache groups. |
| Draw the login scene | Fetch assets after the server returns the saved tile. The WebGL terrain preview selects the square from the saved tile. Terrain and static models use exported texture sprites. Draw the default avatar from identity kit meshes and follow the confirmed tile. Add worn models and equipment-specific animations next. Keep asset download and scene loading separate from the session lifecycle. | Browser renders the square selected by the real session and reports missing assets without dropping the session. |
| Walk across a scene boundary | Walk clicks use the existing native movement input. The in-process browser endpoint reads the authoritative tile at tick completion. Neighboring squares stream from the local cache as the player crosses boundaries. | Browser clicks produce correct walking, blocked tiles stay blocked, and the avatar stays in sync when a neighboring square loads. |
| Add visible gameplay | Players and NPCs use the native visibility sets. Add ground item meshes, inventory actions and equipment one domain at a time. Reuse the current server-side visibility and interaction rules. | Two browser sessions and one native session can observe the same actors and world changes. Disconnects release player slots and persist normally. |

The page and server currently use version 1 of a small JSON WebSocket contract. Asset versioning should be independent of this protocol. Keep the current revision in the manifest and publish assets separately from the Python tick loop. Cache data stays outside source and distributable ZIPs.

For NPCs and other players, extend the browser view from the existing observer pipeline. Reuse its final build area and visible entity sets, and keep native packet names aligned with rsprox. Avoid adding a second movement or collision implementation.

Player RUN reconstruction follows TSPS commit `7b4e860766b7f15a7c11542d6cd4631ba12e13fd` (revision 243, cache 2796): server `PlayerSession.createPlayerView` sends the compact endpoint and movement type, client `PlayerMovementSync.receiveUpdate` calls `buildRunTargetPath`, and the renderer's `render/render/collision` provides the installed map square's flags. Python_RS keeps authoritative route finding, step validation and native movement encoding in Python. The browser consumes only the confirmed endpoint and traversal; it reconstructs RUN through `OsrsRouteFinder32` and appends WALK directly. Pending loc geometry does not invalidate installed collision; an absent square or collision map supplies `OBJECT_ROUTE_BLOCKER`. Loc updates replace the published collision with the new map data, rather than selecting a server-provided visual corner.

Run `node --test tests/test_web_player_corners.mjs` and `python -m unittest discover -s tests -p 'test_web_browser_ticks.py'` from the repository root. The regression tests cover a compact two-step corner, an opening loc's old and newly installed collision, missing collision tiles, repeated 45-degree turns during loc reloads, bridge planes, boat traversal, and unchanged native packet encoding.

Follow-camera focal motion uses TSPS `client/render/render/camera2.ts:updateCameraFollow` → `client/render/FollowFocal.ts:easeFollowFocal` at commit `7b4e860766b7f15a7c11542d6cd4631ba12e13fd` (revision 243/cache 2796). Previously the scene placed its camera directly on the drawn actor, so a 45-degree turn abruptly changed camera motion along with the client's turning speed. The focal point now follows the rendered absolute fine coordinates with TSPS's 1/16-per-cycle easing and snap/stall rules. Player/NPC positions, animation steps, terrain grounding, culling and the minimap remain based on the actual actor position; this does not replace the existing camera projection/orbit. Tests: `node --test tests/test_web_camera_follow.mjs` includes the TSPS focal values at 30/60/144/240 FPS, turn slowdown, map origin changes, teleports and stalls.

The local service binds to loopback. Before hosting it for other players, add HTTPS/WSS, deployment-specific origins, and request limits. Measure browser asset size and per-session tick traffic once the first walk test passes.
