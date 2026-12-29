# Python_RS browser client

The standalone page connects to Python_RS over a local WebSocket and renders the world in WebGL2. The server owns movement and game state. The browser handles revision 243 packets, assembles scenes in workers and draws the published geometry.

Follow the [WebGL scene performance plan](../docs/Python_RS-WebGL-Scene-Performance-Plan.md) for architecture, evidence and outstanding checks. The port follows RuneLite rev243 for client logic and RuneLite GPU 1.13.10 for active drawing and resource ownership. Use packed cache 2796 for data, TSPS for browser techniques and matched Python_RS results for acceptance.

For client logic, search `named/src/` in `r243.zip` first. Use the
[client reference guide](../AGENTS.md#client-and-rendering-references) to
verify each path against the original callbacks. Keep the client archive
outside the repository and separate from the runtime game cache.

The [interface guide](../docs/Python_RS-WebGL-Interfaces.md) traces
login, widget loading, CS2, input validation and outstanding interactions.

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

Keep `r243.zip` as the baseline and prepare the new revision separately.
Its `named/changes.tsv` compares 241 to 243 only. Recheck names, descriptors
and [packet layouts](../docs/protocol-diff.md) against the target build.
For a clean rebuild of the 243 mappings, see `named/README.md` and
`named/tool/setup.sh` in the archive. They also require the external
r241 source checkout, Gradle dependencies, Python 3 and JDKs 17 and 21+.
After verifying the new build, update the archive, GPU and cache references together.

When upgrading revisions, compare RuneLite’s latest [regions.txt](https://github.com/runelite/runelite/blob/master/runelite-client/src/main/resources/net/runelite/client/plugins/gpu/regions/regions.txt) with the importer’s pin. Review the changes, update the [importer pin](scripts/runelite/import-map-areas.mjs) and [BSD notice](render/LICENSE-mapAreas.txt) together, then run `node web/scripts/runelite/import-map-areas.mjs` from the repository root. Repeat with `--check` to compare against the pin.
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

The browser streams ordinary 64×64 squares, keeps resident geometry and can restore compatible completed products from IndexedDB. It samples heights across loaded edges and publishes collision and picking with scenery changes. House templates and moving decks have separate owners.

Players and NPCs use the server's observer sets. Local and nearby players use appearance kits, worn equipment, movement and action sequences. Each visible player has its own sorted face order. See [actor rendering](../docs/Python_RS-WebGL-Actor-Rendering.md) for NPC modes and [minimap and camera](../docs/Python_RS-Minimap.md) for sailing controls. Check equipment, interactions, hitsplats and projectiles during travel and combat. Middle-drag to orbit and tilt, scroll to zoom and left-click loaded terrain to walk.

To pre-export map squares, install Node.js 22 or newer and run the offline command after the first launch. No npm packages are needed.

```sh
python -m web.export_scene --output web-assets --square 50,50
```

Repeat `--square` for more squares. The command defaults to `50,50`. It uses the browser render worker's cache loaders and writes hashed square files with a manifest. Pass `--scene-dir web-assets` when starting the browser server with the cache attached.

Offline exports are a development path. Use `python -m web --cache PATH --scene-dir EXPORT_PATH` with the cache for login and actors. The title screen requires binary, sprite and font indices. Keep cache assets and generated scenes outside source distributions. Check legacy floor colours, shaped overlays, neighbour blending, terrain textures and missing model handling when changing either loader.

## Sidebar plugins

The sidebar appears when the title screen is ready. Configuration exposes client settings and plugin controls, and Notes saves locally. `Ctrl+F11` collapses or restores the whole sidebar. `Ctrl+F12` closes or reopens the last plugin panel.

Plugins use the shared `ClientToolbar`. Register a `NavigationButton` in `startUp()` and remove the same button in `shutDown()`. Its `panel` factory returns a DOM `element` and can return a `dispose` callback to clean up panel subscriptions. Plugin state lives across login transitions. The sidebar uses TSPS's dock and overlay breakpoints and resizes the existing game canvas.

The sidebar follows TSPS commit `50f1ef12f`. `OsrsClient` starts the RuneLite runtime, `GameContainer` watches game state and responsive gameframe changes, and `Sidebar` subscribes to the toolbar, panel state, and sidebar settings. Run `python -m tools.profile_sidebar --cache PATH --chromium CHROMIUM` to verify the title-to-world lifecycle, docking, keyboard and pointer controls, configuration, and device emulation in Chromium.

## Integration checks

Keep native and browser sessions in sync across login, travel, scenery changes and logout. Test wrong passwords, resize, disconnect, slot release, saves, missing assets, blocked movement and two browser observers alongside a native player. Keep asset versioning separate from packet handling and asset publication off the tick loop.

Player RUN reconstruction follows TSPS commit `7b4e860766b7f15a7c11542d6cd4631ba12e13fd` (revision 243, cache 2796): server `PlayerSession.createPlayerView` sends the compact endpoint and movement type, client `PlayerMovementSync.receiveUpdate` calls `buildRunTargetPath`, and the renderer's `render/render/collision` provides the installed map square's flags. Python_RS keeps authoritative route finding, step validation and native movement encoding in Python. The browser consumes only the confirmed endpoint and traversal; it reconstructs RUN through `OsrsRouteFinder32` and appends WALK directly. Pending loc geometry does not invalidate installed collision; an absent square or collision map supplies `OBJECT_ROUTE_BLOCKER`. Loc updates replace the published collision with the new map data, rather than selecting a server-provided visual corner.

Run `node --test tests/test_web_player_corners.mjs` and `python -m unittest discover -s tests -p 'test_web_browser_ticks.py'` from the repository root. The regression tests cover a compact two-step corner, an opening loc's old and newly installed collision, missing collision tiles, repeated 45-degree turns during loc reloads, bridge planes, boat traversal, and unchanged native packet encoding.

Follow-camera focal motion uses TSPS `client/render/render/camera2.ts:updateCameraFollow` → `client/render/FollowFocal.ts:easeFollowFocal` at commit `7b4e860766b7f15a7c11542d6cd4631ba12e13fd` (revision 243/cache 2796). Previously the scene placed its camera directly on the drawn actor, so a 45-degree turn abruptly changed camera motion along with the client's turning speed. The focal point now follows the rendered absolute fine coordinates with TSPS's 1/16-per-cycle easing and snap/stall rules. Player/NPC positions, animation steps, terrain grounding, culling and the minimap remain based on the actual actor position; this does not replace the existing camera projection/orbit. Tests: `node --test tests/test_web_camera_follow.mjs` includes the TSPS focal values at 30/60/144/240 FPS, turn slowdown, map origin changes, teleports and stalls.

The local service binds to loopback. Before hosting it for other players, add HTTPS/WSS, deployment-specific origins, and request limits. Measure browser asset size and per-session tick traffic during login, walking and travel.
