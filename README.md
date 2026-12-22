# Python_RS

## Game cache

Place the extracted [OpenRS2 cache 2796](https://archive.openrs2.org/caches/runescape/2796/disk.zip) for revision 243 in the project's `cache/` directory. If you already have the cache, move the existing `main_file_cache.dat2` and `main_file_cache.idx*` files into that directory beside `GAME_CACHE_HERE.txt`. Git ignores the packed files.

Run `python start.py` or `python -m web` for [WebGL](web/README.md). For the native server with RSProx, run `python main.py --revision 243`.

The launchers and scene exporter use the project cache by default. If its data file is missing, they also check `DATA_DIR/cache` for existing installations. Pass `--cache PATH` to select another directory explicitly.
