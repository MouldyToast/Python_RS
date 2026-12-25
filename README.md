# Python_RS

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

## Static world startup

Both server launchers prepare the revision-243 world before accepting players. One coordinator reads the cache and publishes results in archive order. All terrain finishes before scenery. The cursor decoder produces temporary per-square placements. The loader retains packed scenery and collision, plus water bitsets. Instances copy prepared zones locally. Gameplay rebuilds should never load static maps.

With the GIL disabled and at least two logical CPUs available to the process, Python_RS uses up to four preparation threads. It uses sequential loading if the GIL is enabled or CPU capacity is unknown or limited to one. All preparation threads exit before gameplay.

Leave `PYTHON_RS_WORLD_WORKERS` unset for automatic selection. To override it, set an integer from `0` to `64` before launch. Zero forces sequential preparation. Positive values request that many threads even with the GIL enabled. Invalid values stop startup. The startup log shows the effective count and its source, for example `Static world preparation workers=4 source=automatic`.

### Verify startup and gameplay

Run these optional diagnostics from the repository root. Each prints the path to a report under `rsprox-py/logs`.

```powershell
py -V:3.15t gc_probe.py world --cache cache --compare-workers
py -V:3.15t gc_probe.py web --cache cache
```

The [worker comparison](Python_RS-Static-World-Loading-Plan.md#automated-scaling-comparison) runs the production loader at 0, 1, 2, 4, 6, 8 and 12 workers in fresh interpreters, independent of the server override. It checks coverage and all three hashes before ranking results. Append `--repeat 3` for alternating order and median timings.

The web profiler uses normal worker selection. Stop with Ctrl+C after playing. The report includes the worker count and source, tick work and intervals, GC pauses, build-area rebuilds and instance timing. Check for `static map calls since first tick scan=0 square=0 terrain=0 tiles=0 locs=0 place=0`.
