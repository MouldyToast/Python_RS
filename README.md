# Python_RS

## Game cache

Run `python start.py` or `python -m web` for [WebGL](web/README.md). Run `python main.py` for the native server with RSProx.

On first launch, Python_RS downloads the configured OpenRS2 disk archive, extracts it into temporary storage and validates it before installing it in `cache/`. Subsequent launches validate the local files without contacting OpenRS2. Git ignores the packed files.

Pass `--cache PATH` to use an existing directory without downloading or changing anything there. Existing installations in `DATA_DIR/cache` are also detected. If validation fails, check the path or move the old cache files aside and restart without an override.

For offline setup, run `python -c "from config import CACHE_DOWNLOAD_URL; print(CACHE_DOWNLOAD_URL)"` to see the download link. Copy the extracted `main_file_cache.dat2` and `main_file_cache.idx*` files directly into `cache/`.

[web/game-cache.json](web/game-cache.json) defines the revision, cache ID and reference hashes. See [updating the snapshot](web/README.md#updating-the-cache-snapshot) when changing revisions.
