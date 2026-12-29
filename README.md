# Python_RS

© 2026 MouldyToast. The [BSD 2-Clause License](LICENSE) applies to original Python_RS code. See [third-party credits and licences](#third-party-credits-and-licences) for other components.

Python_RS is a Python game server for Old School RuneScape revision 243.
Play through the integrated WebGL browser client or connect a native client
through RSProx. Both modes use OpenRS2 cache 2796 and the same player saves in `saves/players/`.

## Quick start

Use Python 3.12 or newer. Run commands from the repository root with the
same Python interpreter for installation and launch.

### WebGL browser client

```sh
python -m pip install "websockets>=15,<17"
python start.py
```

Wait for the browser-ready message, then open [http://localhost:8080](http://localhost:8080)
and sign in with a test account. The first launch can take longer while
the server downloads the cache and prepares the world.

`python -m web` starts the same launcher. To use another browser port,
run `python start.py --browser-port 8081` and open the address printed in
the terminal. See the [browser guide](web/README.md) for controls and settings.

### Native client

```sh
python main.py
```

Connect through [RSProx](https://github.com/blurite/rsprox) using the
[server's public modulus](#server-keys). Both launchers start the game
server on port 43594. Stop the running launcher with Ctrl+C before switching
modes.

## Game cache

Python_RS looks for the disk cache in `cache/` and then in `DATA_DIR/cache`
(`data/cache` by default). If neither contains the data file, it downloads
the configured OpenRS2 archive, extracts it in temporary storage and
validates it before installation. Later launches validate the local files.

- To use an existing cache, pass `--cache PATH` to either launcher. Supply the
  directory containing `main_file_cache.dat2` and the `main_file_cache.idx*`
  files. An explicit path is read-only and disables automatic download.
- For offline setup, print the archive URL with
  `python -c "from config import CACHE_DOWNLOAD_URL; print(CACHE_DOWNLOAD_URL)"`.
  Download it on a connected machine and copy the extracted data and index
  files directly into `cache/`.
- If validation fails, check the directory and cache version. Move an
  incomplete or mismatched installation aside before retrying automatic
  setup without `--cache`.

[web/game-cache.json](web/game-cache.json) defines the revision, cache ID
and reference hashes. See [updating the cache snapshot](web/README.md#updating-the-cache-snapshot)
when changing revisions.

## Server keys

Each checkout loads its private key from `rsprox-py/key.pem` relative to
the repository root. The server accepts an unencrypted PKCS #1 or PKCS #8
key and generates a PKCS #8 key if the file is absent. It writes the public
modulus to `rsprox-py/modulus.txt`. The integrated WebGL client receives it
automatically. Update any fixed modulus in an external proxy or client when
the key changes.

The server does not search the old home-directory location. Keep the
private key out of Git and replace any key that was previously committed.

Free-threaded Python can run independent RSA operations in parallel. The same code works serially when the GIL is enabled. This implementation uses input blinding and verifies the result of each private operation. Python integer arithmetic has variable timing, and this experimental implementation has not been independently reviewed for side-channel resistance.

## Static world startup

Both launchers prepare terrain, scenery and collision before accepting
players. Preparation threads exit before gameplay. Leave
`PYTHON_RS_WORLD_WORKERS` unset for automatic selection.

| Setting | Effect |
|---|---|
| Automatic | With the GIL disabled and at least two available logical CPUs, use up to four preparation threads. Otherwise load sequentially. |
| `PYTHON_RS_WORLD_WORKERS=0` | Force sequential preparation. |
| `PYTHON_RS_WORLD_WORKERS=1` through `64` | Request that many preparation threads, even with the GIL enabled. |
| `--asset-workers N` | Set the separate WebGL asset delivery pool. The default is two threads. |

The startup log reports the selected count and its source. Browser workers
build rendering assets separately. On Windows with free-threaded CPython
3.15 installed, use the same interpreter for both commands.

```powershell
py -V:3.15t -m pip install "websockets>=15,<17"
py -V:3.15t start.py
```

## Diagnostics

Normal startup runs without profiling. With a cache installed in `cache/`,
run one of these commands from the repository root. Reports are written
under `rsprox-py/logs/`.

| Purpose | Command |
|---|---|
| Measure sequential world preparation | `python gc_probe.py world --cache cache` |
| Measure preparation with four threads | `python gc_probe.py world --cache cache --workers 4` |
| Compare worker counts and verify checksums | `python gc_probe.py world --cache cache --compare-workers` |
| Repeat collision and routing checks | `python gc_probe.py world --cache cache --collision-runs 5` |
| Capture browser scene and frame timing | `python browser_probe.py` |
| Measure server ticks during browser play | `python gc_probe.py web --cache cache` |
| Measure server ticks during native play | `python gc_probe.py main --cache cache` |

For the browser probe, use the printed address, keep the tab open and
press Ctrl+C in the terminal after playing. The compact JSON summarises
the run. The compressed full report includes coordinates, settings, cache
activity, uploads and frame timing.

<a name="outstanding-static-world-checks"></a>

### Verify startup and gameplay

Use either gameplay mode of `gc_probe.py` to check that static maps stay
in memory. Walk across a map boundary, teleport, return, enter and leave
an instance, then log back in. Stop the probe with Ctrl+C. The report
should show zero static map calls after the first tick.

```text
static map calls since first tick scan=0 square=0 terrain=0 tiles=0 locs=0 place=0
```

Check collision, scenery and movement on return. Compare server tick work,
instance creation and browser draw times separately.

## Third-party credits and licences

Third-party code, data and assets retain their own licences and copyright notices, including those in individual source files.

- [TSPS](https://github.com/RSPSApp/tsps) by dennisdev and xrsps provided code and data for the [cache and model reader](web/LICENSE-cache-model-reader), [RuneLite-style client features](web/runelite/LICENSE-TSPS) and [weapon animations](data/LICENSE-tsps-weapon-stances).
- [RuneLite](https://github.com/runelite/runelite) and [Quest Helper](https://github.com/Zoinkwiz/quest-helper) provided [sidebar and panel images](web/public/runelite/LICENSE.md). RuneLite also provided the [GPU map area definitions](web/render/LICENSE-mapAreas.txt).
- The [minimap image renderer](web/rs/map/MinimapImageRenderer.js) includes work by dennisdev, Abex and Mark.
- The browser client uses [Foxglove’s wasm-bz2](https://github.com/foxglove/wasm-bz2) and Julian Seward’s libbzip2. See the [compression library notices](web/rs/compression/wasm-bz2/LICENSE).

Python_RS uses [OpenRune](https://github.com/OpenRune/OpenRune-Server) as a gameplay reference and [RSProx](https://github.com/blurite/rsprox) for native client connections and protocol comparisons.

The [OpenRS2 Archive](https://archive.openrs2.org/) supplies the game cache. The project licence does not cover Jagex’s Old School RuneScape game data, assets or trademarks.
