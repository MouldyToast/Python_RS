# Python_RS

© 2026 MouldyToast. The [BSD 2-Clause License](LICENSE) applies to original Python_RS code. See [third-party credits and licences](#third-party-credits-and-licences) for other components.

Python_RS is a Python game server for revision 243, with native connections
through RSProx and a local WebGL2 client. Both use OpenRS2 cache 2796 and
the same server for movement, combat, skills and saved characters. Browser
coverage varies by interface and gameplay path. See the [documentation index](docs/README.md)
for supported routes, limitations and verification.

## Run locally

Use Python 3.12 or newer from the repository root. Keep the bundled definitions
and `data/osrs-dumps` in place. For browser play, install the WebSocket dependency
in the interpreter you will launch.

```sh
python -m pip install "websockets>=15,<17"
python start.py
```

Open [localhost:8080](http://localhost:8080) in a WebGL2 browser. The equivalent
command is `python -m web`. See [browser options](web/README.md#run-locally)
for ports, free-threaded Windows setup and offline exports.

For a native connection run `python main.py` instead and select the
`rsprox-py` target in RSProx. The native server binds to `0.0.0.0:43594`.
Keep the two launchers separate as they use the same game port.

Returning desktop players see [Welcome](docs/reference/webgl-interfaces.md#login-and-restoration)
in RuneLite and WebGL. Click Play or the banner, or press Escape to enter the game.
New accounts, mobile browsers, Wilderness logins in the listed areas and resumed Fight Cave
runs enter directly.

## Game cache

On first launch, Python_RS downloads the configured OpenRS2 disk archive, extracts it into temporary storage and validates it before installing it in `cache/`. Subsequent launches validate the local files without contacting OpenRS2. Git ignores the packed files.

Pass `--cache PATH` to use an existing directory without downloading or changing anything there. Existing installations in `DATA_DIR/cache` are also detected. If validation fails, check the path or move the old cache files aside and restart without an override.

For offline setup, run `python -c "from config import CACHE_DOWNLOAD_URL; print(CACHE_DOWNLOAD_URL)"` to see the download link. Copy the extracted `main_file_cache.dat2` and `main_file_cache.idx*` files directly into `cache/`.

[web/game-cache.json](web/game-cache.json) defines the revision, cache ID and reference hashes. See [updating the snapshot](docs/reference/revision-upgrade.md) when changing revisions.

## Server keys

Each checkout keeps its server files in `rsprox-py/` beside `config.py`, regardless of the launch directory. On startup the server loads an existing unencrypted PKCS #1 or PKCS #8 `key.pem` there, or generates a new PKCS #8 key if absent. It writes the matching public modulus to `rsprox-py/modulus.txt`. Keep the private key out of Git.

The server no longer searches the old home-directory location. A fresh checkout generates its own key. Update any external proxy or client that uses a fixed modulus. Replace any key that was previously committed. The integrated WebGL client receives the modulus automatically.

Free-threaded Python can run independent RSA operations in parallel. The same code works serially when the GIL is enabled. This implementation uses input blinding and verifies the result of each private operation. Python integer arithmetic has variable timing, and this experimental implementation has not been independently reviewed for side-channel resistance.

## Diagnostics

For the [Stage 0B Windows reversals](docs/evidence/webgl-measurements.md#ordinary-reversals),
stop other local servers on port 8080. In the VS Code PowerShell terminal
at the repository root, with your usual WebGL setup and cache 2796, run

```powershell
git switch rev243_pure_python
git pull --ff-only origin rev243_pure_python
py -V:3.15t -m tools.scene_probe --only transitions
```

Allow several minutes. Keep each temporary Microsoft Edge window
visible and focused and leave the mouse and keyboard alone. The probe
uses the WebSocket dependency from `start.py`. It opens and closes
paired doors and a gate, chops a tree, mines copper, waits for both
respawns and travels during a controlled door and tree reversal.
It handles login, menus, clicks, travel and shutdown. For a
separate cache append `--cache "C:\path\to\cache"` to the Python command.
Share **only** the ZIP printed at the end under `rsprox-py/logs`, even
on a partial run. Keep the local folder.

If one visit needs a retry, replace `transitions` with `doors`, `gate`,
`tree`, `copper` or `mixed`. Keep prior results. The
[healthy retry](docs/evidence/webgl-measurements.md#windows-healthy-walk-result)
uses `--only healthy`. The original schedules remain available with
`--only checks` (four), `--only reconnect` (three), `--only paving`
(one), `--only followup` (eleven) or no option (33).

[Server startup and gameplay probes](docs/evidence/server-startup.md) cover
automatic world preparation, overrides, checksums and tick timing.
Use `python browser_probe.py` for the [Windows browser route](docs/plans/webgl-scene.md#windows-browser-route).
For client research follow [AGENTS.md](AGENTS.md#client-and-rendering-references).
Running the server does not require a deobfuscated client.

### Benchmark your current code

From the repository root in VS Code PowerShell, run this once, edit the
game, then run the same command again.

```powershell
py -V:3.15t -m tools.benchmark run quick
```

No commit, branch switch or clean checkout is needed. Save your files
before starting and leave them unchanged until the ZIP is printed.
Use cache 2796, the usual free-threaded environment, Edge and a free
port 8080. Leave Edge focused and let the runner handle input.
If focus is lost return with Alt+Tab. Press Ctrl+C once to stop.

Quick prepares one world and checks the edit twice with fresh accounts
and profiles. The first run prints timings and saves a ZIP under
`rsprox-py/logs`. Later runs show current and previous values and percentage
changes against the latest complete run of the same schedule. Negative
changes mean less elapsed time or memory. A small change can be noise.
If conditions differ, keep the new measurement and start a new comparison
from there. Share the printed ZIP even on failure. Keep the previous ZIP
for independent replay.

| Command after `py -V:3.15t -m tools.benchmark` | When to use it |
|---|---|
| `run quick` | Everyday edit, walk, duplicate, replacement and deletion |
| `run quick --workload journey` | Also check travel, reconnect, worker rebound and second walk |
| `run compare` | Repeat Quick and require a comparison with a saved Quick run |
| `run compare --baseline "C:\path\to\before.zip"` | Choose a specific earlier Quick result |
| `run full` | Six pairs of current journey visits, compared with the previous Full run when available |
| `compare "C:\path\to\before.zip" "C:\path\to\after.zip"` | Recheck both saved runs without opening Edge |

Use the same workload for both runs. Add `--baseline PATH` to Quick or
Full to require a specific previous result. All live modes accept
`--cache PATH`. [Working comparisons](docs/reference/benchmarks.md#working-comparisons)
are for development. Calibration and the historical controls below have
separate input requirements.

### B2C Windows validation

Use this once to check the recipes on the same Windows 11, Edge and RTX
3060 Ti setup. Keep mains power, monitor and refresh settings unchanged,
close other heavy work and free port 8080. From the updated repository
root in VS Code PowerShell run

```powershell
py -V:3.15t -m tools.benchmark validate
```

Allow roughly eight minutes after setup, based on estimates of
40 s per edit and 65 s per journey. The command uses cache 2796 and
accepts `--cache PATH`. Leave the working files unchanged during capture.
It opens ten fresh profiles in sequence, with one shared world. Leave
Edge visible and focused. If focus changes, return with Alt+Tab.
The runner checks the affected visit before repeating its whole block.
To interrupt, press Ctrl+C once and let cleanup finish.

Keep the folder and SHA-256. Share only the printed `benchmark-B2C-*.zip`
under `rsprox-py/logs`, including on failure. Record your power and display
settings alongside it. [Validation](docs/reference/benchmarks.md#b2c-validation)
uses a separate history. It never selects or replaces a Quick or Full
result. Continue using `run quick` for everyday before and after checks.
A different driver starts a new comparison series.

### Time benchmark preflight

To investigate a slow start on Windows, run this once from the repository
root with port 8080 free, preferably before the first benchmark of the day.

```powershell
py -V:3.15t -m tools.benchmark preflight
```

Share the console output. It times the usual input checks and immediately
rechecks the checkout. It uses the same cache and Edge prerequisites as
Quick and accepts `--cache PATH`. It does not start the world, open Edge,
write a ZIP or change your previous result. An ordinary
[working run](#benchmark-your-current-code) also saves the breakdown in
its ZIP. See [what the times include](docs/reference/benchmarks.md#working-input-timings).

### B1 reproducible edit capture

Use this for the accepted [B1 control](docs/evidence/benchmarks.md#accepted-windows-b1-control).
It is independent of the Stage 0B reversal command above. Use a Windows
checkout with the [pinned runtime](docs/evidence/benchmarks.md#fixed-runtime), clean files, Git history through `6b8bca7e`, cache 2796,
Microsoft Edge and the usual free-threaded WebGL Python environment.
Free port 8080. From the repository root in VS Code PowerShell run

```powershell
py -V:3.15t -m tools.benchmark run healthy-edit-v1
```

For a different cache append `--cache "C:\path\to\cache"`. If Git reports
a missing historical commit in a shallow clone, fetch the missing history
before retrying. Leave the checkout unchanged until the run finishes.
If a runtime file differs, preserve your work. Run from a clean checkout
of this B1 revision. The runner never switches revisions or exports files.

The runner checks the inputs and prepares one world. It prints the
elapsed setup time, then opens four fresh Edge profiles in sequence.
Keep each window focused and leave input to the runner.
It checks the ZIP and prints its SHA-256 and path under
`rsprox-py/logs`. To interrupt, press Ctrl+C once and allow time for cleanup.
Keep the local folder and share **only the printed ZIP**, even for an
interrupted or flagged run. There is no performance verdict.

To [reconstruct a B1 result](docs/reference/benchmarks.md#b1-capture-and-replay)
offline with Python 3.12+ and the same driver version, use the saved ZIP path

```powershell
py -V:3.15t -m tools.benchmark replay "C:\path\to\benchmark-B1-result.zip"
```

### B2B Windows readiness check

Use the [current code workflow](#benchmark-your-current-code) on the usual
RTX 3060 Ti with the same power and display settings. To repeat the [accepted Windows
journey](docs/evidence/benchmarks.md#accepted-windows-b2b-quick), run

```powershell
py -V:3.15t -m tools.benchmark run quick --workload journey
```

[Readiness checks](docs/reference/benchmarks.md#b2b-readiness) and setup
timings are automatic. The earlier `--ready` spelling also works.
No calibration is needed.

### B2A Windows Quick check

For historical reproduction only, use the pinned runtime with the [B1 prerequisites](#b1-reproducible-edit-capture),
the same RTX 3060 Ti, mains power and monitor settings. Free port 8080 and
close other heavy work. In VS Code PowerShell at the repository root run

```powershell
py -V:3.15t -m tools.benchmark run quick --historical
```

This is the shortest [B2A check](docs/reference/benchmarks.md#b2a-modes).
Expect one world setup and two fresh Edge windows in sequence. The
[accepted Windows run](docs/evidence/benchmarks.md#accepted-windows-b2a-quick)
took 79.39 seconds after 101.26 seconds of setup. The 1–2 minute target
excludes setup.
Both visits use the same verified production code. They check one explicit
walk, duplicate, replacement and deletion. Quick gives no performance verdict.

Leave input to the runner. If you switch away, return to the current Edge
window using Alt+Tab. Wait for the runner to finish checking that visit.
Only a focus interruption with otherwise valid evidence permits a repeat
of the whole pair or block. Press Ctrl+C once to stop and allow cleanup.
Keep the folder and digest. Share **only the printed B2A ZIP** under
`rsprox-py/logs`, including on failure. Replay is automatic.

Keep `--historical` for these controls. Add `--ready` to reproduce schema 5. Use
`quick --workload journey` for both walks and reconnect, `compare` for
six edit pairs, `full` for six journey pairs or `calibration` for six
four-visit journey blocks. Compare and Calibration accept either
`--workload edit` or `--workload journey`. For a scheduled break between
groups append e.g. `--pause-seconds 30`. All modes accept `--cache PATH`.
Use the [offline commands below](#b2-windows-calibration) with the B2A ZIP
path. Only compatible complete non-preview screens can be pooled.
Quick is replay-only.

### B2 Windows calibration

This original schema 3 command preserves the no-retry control. It is
unnecessary for [routine Quick checks](#benchmark-your-current-code). Use the same pinned
checkout, history, cache, port and Edge prerequisites as B1. Use the
RTX 3060 Ti, normal mains power and the same monitor and refresh setting
throughout. Close other heavy work. From the repository root in VS Code
PowerShell run

```powershell
py -V:3.15t -m tools.benchmark run healthy-edit-b2
```

Leave each window focused and let the runner handle all input. It prepares
one world, opens 24 fresh Edge profiles in a fixed order and checks one
ZIP under `rsprox-py/logs`. Allow about half an hour based on B1 visit
lengths. Supply `--cache "C:\path\to\cache"` if needed. Keep the checkout
unchanged. Ctrl+C once requests cleanup and a partial result. Share **only
the printed B2 ZIP**, including on failure. Keep the original and printed
SHA-256. Do not repeat individual visits or select a better run.

For offline review of an existing ZIP, use the same driver. The
[reader](docs/reference/benchmarks.md#b2-control-screen) also compares
separate compatible B2 worlds when available. No extra capture is needed
to produce the report.

```powershell
py -V:3.15t -m tools.benchmark replay "C:\path\to\benchmark-B2-result.zip"
py -V:3.15t -m tools.benchmark compare "C:\path\to\first.zip" "C:\path\to\second.zip"
```

## Third-party credits and licences

Third-party code, data and assets retain their own licences and copyright notices, including those in individual source files.

- [TSPS](https://github.com/RSPSApp/tsps) by dennisdev and xrsps provided code and data for the [cache and model reader](web/LICENSE-cache-model-reader), [RuneLite-style client features](web/runelite/LICENSE-TSPS) and [weapon animations](data/LICENSE-tsps-weapon-stances).
- [RuneLite](https://github.com/runelite/runelite) and [Quest Helper](https://github.com/Zoinkwiz/quest-helper) provided [sidebar and panel images](web/public/runelite/LICENSE.md). RuneLite also provided the [GPU map area definitions](web/render/LICENSE-mapAreas.txt).
- The [minimap image renderer](web/rs/map/MinimapImageRenderer.js) includes work by dennisdev, Abex and Mark.
- The browser client uses [Foxglove’s wasm-bz2](https://github.com/foxglove/wasm-bz2) and Julian Seward’s libbzip2. See the [compression library notices](web/rs/compression/wasm-bz2/LICENSE).

Python_RS uses [OpenRune](https://github.com/OpenRune/OpenRune-Server) as a gameplay reference and [RSProx](https://github.com/blurite/rsprox) for native client connections and protocol comparisons.

The [OpenRS2 Archive](https://archive.openrs2.org/) supplies the game cache. The project licence does not cover Jagex’s Old School RuneScape game data, assets or trademarks.
