"""
RSProx-Py: Offline OSRS game server.

Usage:
cache-oldschool-live-en-b239-2026-06-30-11-15-04-openrs2#2615
https://archive.openrs2.org/caches/runescape/2615/disk.zip
    python main.py --cache ~/.runelite-offline/cache --revision 239
"""

import os
import asyncio
import logging
import argparse
import gzip
import subprocess
import threading
import shutil
import socket
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from config import DATA_DIR
from config import RUNELITE_HOME

from config import (
    RSPROX_HOME, create_directories, RSA_KEY_FILE,
    HTTP_SERVER_PORT, JavConfig,
)
from net.crypto import load_or_generate_rsa_key, get_modulus_hex
from net.http_server import HttpServer

logger = logging.getLogger("rsprox.main")

# Global state
_http_server: HttpServer = None


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    # Component clicks are logged at DEBUG in
    # engine/process/player_input_process.py (:181 IF_BUTTON,
    # :186 IF_BUTTONX). Raise just that logger so button packets are
    # visible without the per-tick noise a global DEBUG produces.
    # Temporary — for the interface-134 settings experiment.
    logging.getLogger("rsprox.input").setLevel(logging.DEBUG)
    # JS5 cache traffic — "served archive=N group=N" is the only evidence
    # that the client actually fetched a patched group, and it sits at
    # DEBUG. Raised on its own child logger so rsprox.gameserver stays at
    # INFO and the per-tick packet log is unaffected.
    # NOTE: a client with a cold cache downloads thousands of groups and
    # each one logs a line. Comment this out for a first-run download.
    logging.getLogger("rsprox.gameserver.js5").setLevel(logging.DEBUG)

# ---------------------------------------------------------------------------
# Offline Mode — local game server, no Jagex connection
# ---------------------------------------------------------------------------
_PLUGIN_HUB_JAR_NAME = "runelite-offline-rev239-pluginhub.jar"
_PROJECT_DIR = Path(__file__).resolve().parent
_BUNDLED_JAR = _PROJECT_DIR / "runelite-offline.jar.gz"


def _resolve_offline_jar() -> Path:
    project_jar = _PROJECT_DIR / _PLUGIN_HUB_JAR_NAME
    if project_jar.is_file():
        return project_jar
    if not _BUNDLED_JAR.is_file():
        legacy_jar = _PROJECT_DIR / "runelite-offline.jar"
        return legacy_jar if legacy_jar.is_file() else RUNELITE_HOME / legacy_jar.name

    cached_jar = RUNELITE_HOME / _PLUGIN_HUB_JAR_NAME
    if cached_jar.is_file() and cached_jar.stat().st_mtime_ns >= _BUNDLED_JAR.stat().st_mtime_ns:
        return cached_jar

    logger.info("Preparing the bundled revision 239 RuneLite JAR for Plugin Hub")
    RUNELITE_HOME.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=RUNELITE_HOME) as directory:
        original = Path(directory) / "original.jar"
        patched = Path(directory) / cached_jar.name
        with gzip.open(_BUNDLED_JAR, "rb") as source, original.open("wb") as target:
            shutil.copyfileobj(source, target)
        properties = "net/runelite/client/runelite.properties"
        with ZipFile(original) as source, ZipFile(patched, "w", compresslevel=4) as target:
            settings = source.read(properties)
            for old, new in (
                (b"runelite.pluginhub.url=http://127.0.0.1:43600/plugins",
                 b"runelite.pluginhub.url=https://repo.runelite.net/plugins"),
                (b"runelite.pluginhub.version=1.12.32-SNAPSHOT", b"runelite.pluginhub.version=1.12.32"),
            ):
                if old not in settings:
                    raise ValueError(f"Unexpected bundled RuneLite setting: {old.decode()}")
                settings = settings.replace(old, new)
            target.comment = source.comment
            for entry in source.infolist():
                data = settings if entry.filename == properties else source.read(entry)
                target.writestr(entry, data, compresslevel=4)
        patched.replace(cached_jar)
    return cached_jar


def _launch_runelite_offline(jav_config_url: str):
    """
    Launch the offline RuneLite shaded JAR directly via java.

    Bypasses RuneLite.exe entirely — no launcher code runs, no update
    pipeline, no REPO_DIR resolution. The shaded JAR contains everything:
    the patched runelite-client, injected-client (rev 239 gamepack),
    runelite-api, and all dependencies in one file.

    Real RuneLite at ~/.runelite/ is untouched and can update normally.
    """

    # --- Find Java ---
    java_exe = None
    # 1. RuneLite's bundled JRE
    local_app = os.environ.get("LOCALAPPDATA", "")
    if local_app:
        bundled = Path(local_app) / "RuneLite" / "jre" / "bin" / "javaw.exe"
        if bundled.exists():
            java_exe = bundled
    # 2. JAVA_HOME
    if not java_exe:
        java_home = os.environ.get("JAVA_HOME", "")
        if java_home:
            jh = Path(java_home) / "bin" / "javaw.exe"
            if jh.exists():
                java_exe = jh
    # 3. PATH
    if not java_exe:
        which = shutil.which("javaw") or shutil.which("java")
        if which:
            java_exe = Path(which)

    if not java_exe:
        logger.error("Java not found. Install Java 21 or RuneLite (which bundles a JRE).")
        return

    try:
        offline_jar = _resolve_offline_jar()
    except (OSError, EOFError, BadZipFile, KeyError, ValueError) as e:
        logger.error("Could not prepare the bundled offline RuneLite JAR: %s", e)
        return

    if not offline_jar.exists():
        logger.error(f"Offline shaded JAR not found: {offline_jar}")
        logger.error("Build it with: cd runelite-offline && .\\gradlew.bat :client:shadowJar -x test")
        logger.error(f"Then copy to: {offline_jar}")
        return

    # --- Launch ---
    # -ea is required for --developer-mode (RuneLite asserts assertions are on).
    # --developer-mode enables loadSideLoadPlugins() which scans
    #   ~/.runelite-offline/sideloaded-plugins/ for plugin JARs.
    # The legacy JAR points Plugin Hub at the local game server.
    client_args = ["--developer-mode", "--disable-telemetry"]
    if offline_jar.name != _PLUGIN_HUB_JAR_NAME:
        client_args.append("--safe-mode")

    args = [
        str(java_exe),
        "-Xmx768m",
        "-Xss2m",
        "-XX:CompileThreshold=1500",
        "-ea",
        "--add-opens=java.base/java.net=ALL-UNNAMED",
        "--add-opens=java.base/java.io=ALL-UNNAMED",
        "-jar", str(offline_jar),
        f"--jav_config={jav_config_url}",
        *client_args,
    ]

    logger.info(f"Launching offline RuneLite: {offline_jar}")
    logger.info(f"  Java: {java_exe}")
    logger.info(f"  --jav_config={jav_config_url}")
    logger.info("  %s", " ".join(client_args))
    try:
        proc = subprocess.Popen(
            args,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        def _stream_rl_output():
            for line in proc.stdout:
                decoded = line.decode("utf-8", errors="replace").rstrip()
                if decoded:
                    print(decoded)
        threading.Thread(target=_stream_rl_output, daemon=True).start()
    except Exception as e:
        logger.error(f"Failed to launch RuneLite: {e}")


async def start_offline_services(cache_dir: str, revision: int = 239):
    """
    Start the game server in offline mode.
    Uses GameServer instead of ProxyServer, serves everything locally.
    """
    global _http_server

    from game_server import OsrsServer

    # 1. RSA key
    rsa_key = load_or_generate_rsa_key(RSA_KEY_FILE)
    proxy_modulus = get_modulus_hex(rsa_key)
    logger.info(f"RSA modulus: {proxy_modulus[:32]}...")
    modulus_file = RSPROX_HOME / "modulus.txt"
    modulus_file.write_text(proxy_modulus)

    # 2. Local jav_config — check for cached file or build a minimal one
    http_host = "127.0.0.1"
    http_port = HTTP_SERVER_PORT
    game_port = 43594

    # Try cached jav_config, then bundled fallback, then fetch from Jagex
    jav_config_cache = RSPROX_HOME / "cache" / f"jav_config_{revision}.ws"
    jav_config_bundled = Path(__file__).parent / "tools" / "jav_config_cached.ws"
    if jav_config_cache.exists():
        jav_config = JavConfig.from_file(jav_config_cache)
        logger.info(f"Loaded cached jav_config from {jav_config_cache}")
    elif jav_config_bundled.exists():
        jav_config = JavConfig.from_file(jav_config_bundled)
        logger.info(f"Loaded bundled jav_config from {jav_config_bundled}")
    else:
        # Last resort: fetch from Jagex (requires internet, one-time)
        logger.info("No cached jav_config — fetching from Jagex (one-time)")
        try:
            jav_config = JavConfig.fetch("https://oldschool.config.runescape.com/jav_config.ws")
            # Cache it for future offline use
            jav_config_cache.parent.mkdir(parents=True, exist_ok=True)
            jav_config_cache.write_text(jav_config.raw_text, encoding="latin-1")
            logger.info(f"Cached jav_config to {jav_config_cache}")
        except Exception as e:
            logger.error(f"Failed to fetch jav_config: {e}")
            logger.error("Place jav_config_cached.ws in the project directory")
            return False

    # Rewrite URLs to point at our local servers
    jav_config = jav_config.replace_codebase(f"http://{http_host}:{http_port}/")
    jav_config = jav_config.replace_param(17, f"http://{http_host}:{http_port}/worldlist.ws")
    jav_config = jav_config.replace_param(25, str(revision))

    # Rewrite auth/account URLs so the client doesn't phone home to Jagex.
    # param=11 = auth.jagex.com, param=20 = social.auth.jagex.com,
    # param=22 = auth.runescape.com, param=28 = account.jagex.com
    local_stub = f"http://{http_host}:{http_port}/"
    for param_id in (2, 11, 20, 22, 28):
        jav_config = jav_config.replace_param(param_id, local_stub)
    # param=13 is the server domain suffix used by the client for address
    # validation.  Set it to empty so any address passes the endsWith() check.
    jav_config = jav_config.replace_param(13, "")
    # param=12 is the initial world ID the client connects to on startup
    jav_config = jav_config.replace_param(12, "1")
    logger.info("Rewrote auth/account URLs and server domain suffix in jav_config")
    # Log key jav_config values so we can verify what the client sees
    for line in jav_config.raw_text.splitlines():
        if any(k in line for k in ["codebase=", "param=13", "param=17", "param=25"]):
            logger.info(f"  jav_config: {line.strip()}")

    # 3. Synthetic world list — single localhost world
    from net.world_list import WorldList
    world_list = WorldList.create_private_server(
        server_host="127.0.0.1",
        world_id=1,
        target_id=0,
        world_name="Offline Server",
    )

    class StaticWorldListProvider:
        """Serves a fixed world list without any network fetch."""
        def __init__(self, wl):
            self._wl = wl
        def get(self):
            return self._wl

    wl_provider = StaticWorldListProvider(world_list)
    logger.info("Using synthetic world list (1 localhost world)")

    # 4. Start HTTP server (jav_config + world list + gamepack)
    _http_server = HttpServer(jav_config, wl_provider, http_host, http_port)
    await _http_server.start()

    # 6. Start the game server (JS5 + login + tick loop)
    cache_path = Path(cache_dir)
    if not cache_path.exists():
        logger.error(f"Cache directory not found: {cache_path}")
        logger.error("Use --cache to specify the path to your OSRS cache files")
        return False

    game_server = OsrsServer(
        cache_dir=cache_path,
        host="0.0.0.0",
        port=game_port,
        revision=revision,
    )
    await game_server.start()

    # 6b. Also listen on 43701 in case a previous run patched the port.
    #     The JAR patcher defaults proxy_port=43701, so any client launched
    #     after an earlier run has 43701 baked in.  This second listener
    #     catches those connections until the user does a clean JAR reset.
    fallback_port = 43701
    if fallback_port != game_port:
        try:
            fallback_server = await asyncio.start_server(
                game_server._on_connect, "0.0.0.0", fallback_port,
            )
            logger.info(f"  Fallback listener on 0.0.0.0:{fallback_port} (catches old patched clients)")
        except OSError as e:
            logger.warning(f"  Could not bind fallback port {fallback_port}: {e}")

    logger.info("=" * 50)
    logger.info("RSProx-Py OFFLINE MODE")
    logger.info(f"  HTTP server:   {http_host}:{http_port}")
    logger.info(f"  Game server:   0.0.0.0:{game_port}")
    if fallback_port != game_port:
        logger.info(f"  Fallback port: 0.0.0.0:{fallback_port}")
    logger.info(f"  Revision:      {revision}")
    logger.info(f"  Cache:         {cache_path}")
    logger.info("=" * 50)

    # 7. Launch RuneLite with jav_config URL
    # The built client has the .runescape.com host check patched out (C2),
    # so we can use plain localhost.
    jav_config_url = f"http://127.0.0.1:{http_port}/javconfig.ws"
    _launch_runelite_offline(jav_config_url)

    return game_server


def _is_server_running(port: int = 43594) -> bool:
    """Check if the game server is already listening."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5) as s:
            return True
    except (ConnectionRefusedError, OSError, TimeoutError):
        return False


def run_offline(cache_dir: str, revision: int = 239):
    """Run in offline game server mode."""
    setup_logging()
    create_directories()

    # --- Smart launch: if server is already running, just open a client ---
    if _is_server_running():
        jav_config_url = f"http://127.0.0.1:{HTTP_SERVER_PORT}/javconfig.ws"
        logger.info("Server already running — launching another client")
        _launch_runelite_offline(jav_config_url)
        # Keep the window open briefly so the user sees the log line,
        # then exit (the server is running in the other window).
        time.sleep(2)
        return

    # --- First launch: start server + open first client ---

    # Ensure cache dir is provided
    if cache_dir is None:
        # Primary: the RuneLite offline home (shares a root with the client's
        # jagexcache). DATA_DIR kept as a fallback for older checkouts.
        _cache_candidates = [
            RUNELITE_HOME / "cache",
            DATA_DIR / "cache",
        ]
        found = next((p for p in _cache_candidates if p.exists()), None)
        if found:
            cache_dir = str(found)
            logger.info(f"Using default cache location: {cache_dir}")
        else:
            logger.error("No cache directory specified. Use --cache /path/to/cache")
            logger.error("Searched:")
            for c in _cache_candidates:
                logger.error(f"  {c}")
            return

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    # Suppress harmless WinError 10054 tracebacks on Windows.
    # The proactor event loop tries to shutdown() sockets that the OSRS
    # client already closed, which raises ConnectionResetError inside
    # an internal asyncio callback we can't try/except around.
    _default_handler = loop.get_exception_handler() or loop.default_exception_handler
    def _quiet_connection_reset(loop, context):
        exc = context.get("exception")
        if isinstance(exc, ConnectionResetError):
            return
        _default_handler(context)
    loop.set_exception_handler(_quiet_connection_reset)

    game_server = None
    try:
        game_server = loop.run_until_complete(start_offline_services(cache_dir, revision))
        if game_server:
            logger.info("Press Ctrl+C to stop.")
            loop.run_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
    finally:
        if game_server is not None:
            svc = getattr(game_server, "account_saving_service", None)
            if svc is not None:
                for session in list(game_server._players.values()):
                    if getattr(session, "fully_ready", False):
                        svc.save(session)
        loop.close()

# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="RSProx-Py: Offline OSRS Game Server")
    parser.add_argument("--cache", type=str, default=None, help="Path to OSRS cache directory (default: ~/.runelite-offline/cache)")
    parser.add_argument("--revision", type=int, default=239, help="Game revision (default: 239)")
    args = parser.parse_args()

    run_offline(args.cache, args.revision)


if __name__ == "__main__":
    main()
