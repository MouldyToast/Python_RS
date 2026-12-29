# Python_RS

© 2026 MouldyToast. The [BSD 2-Clause License](LICENSE) applies to original Python_RS code. See [third-party credits and licences](#third-party-credits-and-licences) for other components.

## Server keys on the experimental Python branch

Each checkout keeps its server files in `rsprox-py/` beside `config.py`, regardless of the launch directory. On startup the server loads an existing unencrypted PKCS #1 or PKCS #8 `key.pem` there, or generates a new PKCS #8 key if absent. It writes the matching public modulus to `rsprox-py/modulus.txt`. Keep the private key out of Git.

The server no longer searches the old home-directory location. A fresh checkout generates its own key. Update any external proxy or client that uses a fixed modulus. Replace any key that was previously committed. The integrated WebGL client receives the modulus automatically.

Free-threaded Python can run independent RSA operations in parallel. The same code works serially when the GIL is enabled. This implementation uses input blinding and verifies the result of each private operation. Python integer arithmetic has variable timing, and this experimental implementation has not been independently reviewed for side-channel resistance.

## Game cache

Run `python start.py` or `python -m web` for [WebGL](web/README.md). Run `python main.py` for the native server with RSProx.

On first launch, Python_RS downloads the configured OpenRS2 disk archive, extracts it into temporary storage and validates it before installing it in `cache/`. Subsequent launches validate the local files without contacting OpenRS2. Git ignores the packed files.

Pass `--cache PATH` to use an existing directory without downloading or changing anything there. Existing installations in `DATA_DIR/cache` are also detected. If validation fails, check the path or move the old cache files aside and restart without an override.

For offline setup, run `python -c "from config import CACHE_DOWNLOAD_URL; print(CACHE_DOWNLOAD_URL)"` to see the download link. Copy the extracted `main_file_cache.dat2` and `main_file_cache.idx*` files directly into `cache/`.

[web/game-cache.json](web/game-cache.json) defines the revision, cache ID and reference hashes. See [updating the snapshot](web/README.md#updating-the-cache-snapshot) when changing revisions.

## WebGL scene architecture

The [WebGL scene performance plan](docs/Python_RS-WebGL-Scene-Performance-Plan.md)
guides the browser port. RuneLite rev243 defines client behaviour and
RuneLite GPU 1.13.10 defines the active rendering path. OpenRS2 cache 2796
provides game data. Use TSPS for browser implementation techniques and
matched Python_RS measurements for acceptance. The plan tracks the
[house verification still required](docs/Python_RS-Stage-3-Evidence.md#windows-and-in-game-checks-still-open)
and distinguishes it from renderer checks.

For client research, start with the readable Java in `named/src/` inside
`r243.zip`. Follow the [client reference guide](AGENTS.md#client-and-rendering-references)
to check mappings and original behaviour. Running Python_RS does not require this archive.

See [players and NPCs](docs/Python_RS-WebGL-Actor-Rendering.md) for
equipment, animation, combat overlays and the unresolved low-pitch raft
comparison. See [minimap, sailing and camera](docs/Python_RS-Minimap.md)
for steering, deck visibility, zoom and input limitations. The browser
uses WebGL2. Hardware comparisons remain open for the cases listed there.

See [WebGL interfaces and input](docs/Python_RS-WebGL-Interfaces.md) for
Welcome, gameframe tabs, chat, banking, the world map and remaining browser gaps.

## Static world startup

For normal WebGL startup on Windows with free-threaded CPython 3.15 installed, run the following from the repository root. `start.py` calls the same launcher as `python -m web`.

```powershell
py -V:3.15t start.py
```

Both server launchers prepare the revision-243 world before accepting players. One coordinator reads the cache and publishes results in archive order. All terrain finishes before scenery. The cursor decoder produces temporary per-square placements. The loader retains packed scenery and collision, plus water bitsets. Instances copy prepared zones locally. Gameplay rebuilds should never load static maps.

With the GIL disabled and at least two logical CPUs available to the process, Python_RS uses up to four preparation threads. It uses sequential loading if the GIL is enabled or CPU capacity is unknown or limited to one. All preparation threads exit before gameplay.

Leave `PYTHON_RS_WORLD_WORKERS` unset for automatic selection. To override it, set an integer from `0` to `64` before launch. Zero forces sequential preparation. Positive values request that many threads even with the GIL enabled. Invalid values stop startup. The startup log shows the effective count and its source, for example `Static world preparation workers=4 source=automatic`.

For example, set `$env:PYTHON_RS_WORLD_WORKERS = '6'` in PowerShell before launch to try six threads on a higher-capacity machine. Use `Remove-Item Env:PYTHON_RS_WORLD_WORKERS` to return to automatic selection.

The WebGL launcher's `--asset-workers` option controls a separate pool for browser asset delivery (default 2). Changing it leaves server world preparation unchanged. Browser-side workers also build rendering assets on demand.

### Verify startup and gameplay

Run the desired command from the repository root with an existing cache. Each prints the path to its report under `rsprox-py/logs`. Normal startup runs without profiling.

| Purpose | Windows command |
|---|---|
| Sequential world preparation, coverage and checksums | `py -V:3.15t gc_probe.py world --cache cache` |
| World preparation with four threads | `py -V:3.15t gc_probe.py world --cache cache --workers 4` |
| Consolidated worker comparison | `py -V:3.15t gc_probe.py world --cache cache --compare-workers` |
| Five repeats of collision and routing workloads after preparation | `py -V:3.15t gc_probe.py world --cache cache --collision-runs 5` |
| WebGL browser scene baseline | `py -V:3.15t browser_probe.py` |
| Server timing during WebGL gameplay | `py -V:3.15t gc_probe.py web --cache cache` |
| Native server gameplay | `py -V:3.15t gc_probe.py main --cache cache` |

Offline world runs use their own worker counts. The [worker comparison](gc_probe.py) launches fresh interpreters with 0, 1, 2, 4, 6, 8 and 12 workers. It checks coverage and all three hashes before ranking results. Append `--repeat 3` for alternating order and median timings.

For the [Windows browser route](docs/Python_RS-WebGL-Scene-Performance-Plan.md#windows-browser-route), open the printed URL in your usual browser. Keep the same origin and settings. Play through a square boundary, return and log back in. Leave the tab open and press Ctrl+C once in the terminal. Upload the printed `browser-scene-*-compact.json` for review and keep the matching `*-full.json.gz` locally. It includes client settings, coordinates, cache outcomes, worker and asset activity, uploads and frame timing. The probe runs only through its own launcher.

Both `gc_probe.py` gameplay modes use normal worker selection. Stop with Ctrl+C after playing. The report includes the worker count and source, tick work and intervals, GC pauses, build-area rebuilds and instance timing. Check for `static map calls since first tick scan=0 square=0 terrain=0 tiles=0 locs=0 place=0`.

### Outstanding static world checks

Server startup through Stage 7E and the automatic four-worker cap were accepted. The following manual checks remain open. Use the gameplay probes above on the original routes with normal worker selection. Keep server build-area timings separate from login preparation, instance creation and browser draw times.

- [ ] Repeat the original cold visits and warm returns. The first-visit targets are below 100 ms for the two 12-decode controls (ticks 41 and 48, originally 286.05 and 248.29 ms) and below 50 ms for the nine-decode control (tick 84, originally 109.16 ms). Preserve warm performance (tick 67, 0.28 ms). Use the original routes to identify visits even when tick numbers change. Check login, boundary walking and teleports.
- [ ] Time instance creation, rebuild and reclamation separately. The old 0.81 ms at tick 91 covered rebuild only. Check rotation, entry, exit, teardown, slot reuse, re-entry and correct collision and scenery after reuse. Use the remaining true copies for rotation and slot checks after encounter migration.
- [ ] Exercise sailing, construction, doors, gates, stairs, bridges, water, roofs, routefinding, projectile blocking, overlapping actors, NPC behaviour, combat and simultaneous transitions. Confirm every cumulative static-map counter above stays at zero throughout gameplay.

## Third-party credits and licences

Third-party code, data and assets retain their own licences and copyright notices, including those in individual source files.

- [TSPS](https://github.com/RSPSApp/tsps) by dennisdev and xrsps provided code and data for the [cache and model reader](web/LICENSE-cache-model-reader), [RuneLite-style client features](web/runelite/LICENSE-TSPS) and [weapon animations](data/LICENSE-tsps-weapon-stances).
- [RuneLite](https://github.com/runelite/runelite) and [Quest Helper](https://github.com/Zoinkwiz/quest-helper) provided [sidebar and panel images](web/public/runelite/LICENSE.md). RuneLite also provided the [GPU map area definitions](web/render/LICENSE-mapAreas.txt).
- The [minimap image renderer](web/rs/map/MinimapImageRenderer.js) includes work by dennisdev, Abex and Mark.
- The browser client uses [Foxglove’s wasm-bz2](https://github.com/foxglove/wasm-bz2) and Julian Seward’s libbzip2. See the [compression library notices](web/rs/compression/wasm-bz2/LICENSE).

Python_RS uses [OpenRune](https://github.com/OpenRune/OpenRune-Server) as a gameplay reference and [RSProx](https://github.com/blurite/rsprox) for native client connections and protocol comparisons.

The [OpenRS2 Archive](https://archive.openrs2.org/) supplies the game cache. The project licence does not cover Jagex’s Old School RuneScape game data, assets or trademarks.
