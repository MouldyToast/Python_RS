# Static world startup and gameplay checks

The owner accepted server preparation through Stage 7E and the automatic
four-worker cap. Historical Windows results on free-threaded CPython 3.15.2
with the GIL off and 12 logical CPUs were 22.154 s sequential and 7.197 s
with four workers. These measure preparation, separately from browser load.
See [production diagnostics](https://github.com/MouldyToast/Python_RS/commit/ea213ae377ce2e4771ccaf231bfcb9c1c2f7966a).

[GameServer](../../game_server.py) selects `_world_workers` before
[GameMapLoader.prepare_world](../../engine/map/map_loader.py). The
[parallel](../../tests/test_parallel_world.py) and [static world](../../tests/test_static_world.py)
tests guard selection, preparation and published products.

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

Offline world runs use their own worker counts. The [worker comparison](../../gc_probe.py) launches fresh interpreters with 0, 1, 2, 4, 6, 8 and 12 workers. It checks coverage and all three hashes before ranking results. Append `--repeat 3` for alternating order and median timings.

For the [Windows browser route](../plans/webgl-scene.md#windows-browser-route), open the printed URL in your usual browser. Keep the same origin and settings. Play through a square boundary, return and log back in. Leave the tab open and press Ctrl+C once in the terminal. Upload the printed `browser-scene-*-compact.json` for review and keep the matching `*-full.json.gz` locally. It includes client settings, coordinates, cache outcomes, worker and asset activity, uploads and frame timing. The probe runs only through its own launcher.

Both `gc_probe.py` gameplay modes use normal worker selection. Stop with Ctrl+C after playing. The report includes the worker count and source, tick work and intervals, GC pauses, build-area rebuilds and instance timing. Check for `static map calls since first tick scan=0 square=0 terrain=0 tiles=0 locs=0 place=0`.

### Outstanding static world checks

The following manual checks remain open. Use the gameplay probes above on the original routes with normal worker selection. Keep server build-area timings separate from login preparation, instance creation and browser draw times.

- [ ] Repeat the original cold visits and warm returns. The first-visit targets are below 100 ms for the two 12-decode controls (ticks 41 and 48, originally 286.05 and 248.29 ms) and below 50 ms for the nine-decode control (tick 84, originally 109.16 ms). Preserve warm performance (tick 67, 0.28 ms). Use the original routes to identify visits even when tick numbers change. Check login, boundary walking and teleports.
- [ ] Time instance creation, rebuild and reclamation separately. The old 0.81 ms at tick 91 covered rebuild only. Check rotation, entry, exit, teardown, slot reuse, re-entry and correct collision and scenery after reuse. Use the remaining true copies for rotation and slot checks after encounter migration.
- [ ] Exercise sailing, construction, doors, gates, stairs, bridges, water, roofs, routefinding, projectile blocking, overlapping actors, NPC behaviour, combat and simultaneous transitions. Confirm every cumulative static-map counter above stays at zero throughout gameplay.
