# Python_RS browser client

The standalone page signs in to Python_RS and shows the server-confirmed login tile, live tick count, and a WebGL preview of textured terrain and static models when the matching map square is present in cache 2777. It uses the revision-243 native login and movement packets. With browser mode enabled, the same Python process publishes the session position when the native tick finishes.

## Run locally

Run the browser launcher from the Python_RS repository root, alongside `main.py`.

Use the same Python environment you normally run Python_RS with. Stop any previous Python_RS process using port 43594 and any older browser service using port 8080 before starting browser mode.

```powershell
python -m pip install "websockets>=15,<17"
python -m web --cache "C:\path\to\cache-2777" --browser-port 8080
```

Startup validates the revision-243 cache against cache 2777 and loads the shared scene definitions before the native game listener and tick loop start. The browser endpoint opens after the game server starts. Map squares and animation assets are built on demand.

Browser asset generation uses two worker threads by default. With free-threaded Python 3.15 on Windows, install the dependencies for that interpreter and launch with:

```powershell
py -V:3.15t -m pip install cryptography "websockets>=15,<17"
py -V:3.15t -m web --cache ".runelite-offline/cache"
```

Pass `--asset-workers 1` for a serial baseline and `--profile-assets` to log each job’s queue time and worker time in milliseconds. Compare cold loads with the same cache and route, since generated assets persist in SQLite across restarts.

Open [http://localhost:8080](http://localhost:8080) and sign in with a test account. Click the ground to move. Ctrl-click sends the native movement modifier, which temporarily inverts the server’s run mode. The browser sends a tile and the avatar only moves when Python_RS reports a new position. Sign out closes the native connection.

Browser mode reads scene data from the same extracted cache 2777 you pass to Python_RS. It builds your current square and nearby squares when the browser requests them, keeps recent results in memory, and fetches new neighbors as the server confirms crossings. There is no scene export step or map-square list. Generated terrain, NPC models, and movement animation assets are also cached on disk under `~/Python_RS/rsprox-py/browser-assets.sqlite3`. Previously generated assets can be served after a server restart. The first visit to an uncached area can take longer.

Nearby players appear according to the native `PLAYER_INFO` observer set. NPCs use the native `NPC_INFO` observer set and cache model geometry with NPC-specific recolors. NPCs use cache-defined idle, walk and run animations when the cache provides supported movement tracks. The worker prepares poses on demand and the renderer interpolates between confirmed tick positions and animation poses. NPCs display their base models while animations load or if a sequence is unavailable. Interactions and combat feedback are still pending. The local avatar and nearby players use the server's default identity kit geometry. The local avatar, nearby players, and NPCs share one render clock for interpolation between server-confirmed tiles. The default player model plays cache sequences 808 (idle), 819 (walk), and 824 (run). The browser chooses the gait from the distance between server-confirmed tiles. With reduced motion enabled it draws a static pose. Worn equipment and weapon-specific movement sequences are pending. The perspective camera follows the avatar. Middle-drag to orbit and tilt, scroll to zoom, and left-click terrain to walk. Tile picking uses the current camera. Actors turn toward their movement. Reduced-motion settings use immediate steps. The browser streams neighboring squares on demand and releases terrain buffers outside the new view. Heights are sampled from both sides of a loaded edge. Clicks work on terrain that has loaded.

The preview uses cache heights, floor colors and terrain textures. Floor underlays blend across neighbouring tiles and map squares. Floor overlays use cached shapes and rotations. Older pre-exported scenes still load with their original floor colours. Animated water, advanced model texture projections and terrain contouring remain separate work.

The previous `python -m net.browser_server` command still starts a separate login and scene viewer. Use `python -m web --cache PATH` for click-to-walk.

Offline scene export remains available for development. Explicitly pass `--scene-dir` to use pre-exported assets. Source cache assets and generated scene files are excluded from this ZIP. Unsupported model formats can leave individual objects unavailable.

## Ground items and backpack

The Ground items panel lists public items and your own private items in the visible zones. Choose **Take** on an item to send the native `OPOBJ3_V2` interaction. The backpack panel shows the server's confirmed contents. Ground items appear in the panel, and the backpack currently supports viewing only.


## Development milestones

| Milestone | Work | Acceptance check |
| --- | --- | --- |
| Standalone login | Serve the page, authenticate using the existing server, return the confirmed tile and session ticks. | Chromium signs in, shows a live clock, signs out, rejects a wrong password, and can sign back in. |
| Prepare a small rev243 asset set | The browser server pins the configuration, map, model, sprite and texture archives to cache 2777 and builds terrain and static models square by square. | With no pre-exported assets, the page can fetch the square containing Lumbridge (50, 50). |
| Draw the login scene | Fetch assets after the server returns the saved tile. The WebGL terrain preview selects the square from the saved tile. Terrain and static models use exported texture sprites. Draw the default avatar from identity kit meshes and follow the confirmed tile. Add worn models and equipment-specific animations next. Keep asset download and scene loading separate from the session lifecycle. | Browser renders the square selected by the real session and reports missing assets without dropping the session. |
| Walk across a scene boundary | Walk clicks use the existing native movement input. The in-process browser endpoint reads the authoritative tile at tick completion. Neighboring squares stream from the local cache as the player crosses boundaries. | Browser clicks produce correct walking, blocked tiles stay blocked, and the avatar stays in sync when a neighboring square loads. |
| Add visible gameplay | Players, NPCs, and ground items use the native visibility sets. Ground item pickup updates the backpack panel. Add scene item meshes, inventory actions and equipment one domain at a time. Reuse the current server-side visibility and interaction rules. | Two browser sessions and one native session can observe the same actors and world changes. Disconnects release player slots and persist normally. |

The page and server currently use version 1 of a small JSON WebSocket contract. Asset versioning should be independent of this protocol. Keep revision 243 in the manifest and publish assets separately from the Python tick loop. Cache data stays outside source and distributable ZIPs.

For NPCs and other players, extend the browser view from the existing observer pipeline. Reuse its final build area and visible entity sets, and keep native packet names aligned with rsprox. Avoid adding a second movement or collision implementation.

The local service binds to loopback. Before hosting it for other players, add HTTPS/WSS, deployment-specific origins, and request limits. Measure browser asset size and per-session tick traffic once the first walk test passes.
