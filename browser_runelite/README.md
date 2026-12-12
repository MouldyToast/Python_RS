# Revision 239 RuneLite in the browser

This launcher runs the repository's revision 239 offline RuneLite JAR using CheerpJ 5.0. Python_RS serves the game and cache protocol over TCP on loopback. The browser connects through a local WebSocket bridge. A service worker installs the socket adapter before CheerpJ starts.

## Run from your editor

1. Open `setup_browser_runelite.py` from the repository root and run it once. It uses the extracted revision 239 cache at `.runelite-offline/cache/`. If you keep the cache elsewhere, edit `CACHE_DIR` at the top of the file.
2. Run `main_browser_runelite.py` to start Python_RS and the browser server. Leave the process running.
3. Open [http://127.0.0.1:43600](http://127.0.0.1:43600) in Chrome or Edge.

Setup needs a JDK 11 or newer on PATH and prepares the browser ZIP from the existing cache files.

## Build with an OpenRS2 ZIP

From the repository root, install Python 3.11+, the server's Python dependencies, a JDK 11+, and a recent Chromium browser. In particular, the browser launcher uses `websockets` and the server uses `cryptography` for login.

Download [OpenRS2 cache 2615](https://archive.openrs2.org/caches/runescape/2615), including the disk ZIP and XTEA keys JSON. Then run:

```sh
python -m pip install "websockets>=14" cryptography
python -m browser_runelite.build --cache-zip /path/to/disk.zip --xtea /path/to/keys.json
python -m browser_runelite
```

Open [http://127.0.0.1:43600](http://127.0.0.1:43600) and sign in with a local Python_RS account. The build expands the offline JAR already tracked in the repository and downloads ASM to compile a small Java bootstrap. `--asm-jar` accepts a local ASM 9.x JAR. Generated JARs and cache files live under `browser_runelite/assets/`.

The browser downloads CheerpJ from Leaning Technologies at runtime. The Java bootstrap loads the revision 239 cache sectors directly from the local server's ZIP into memory. Cache updates are kept in memory for the active client session. Use [CheerpJ under its applicable licence](https://cheerpj.com/docs/licensing). The cache adapter is specific to the bundled RuneLite JAR. Browser audio, desktop plugins, and inventory dragging still need validation.
