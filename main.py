"""
Usage:
    python main.py --cache ~/.runelite/cache --revision 243
"""

import os
import asyncio
import logging
import argparse
from pathlib import Path

from config import DATA_DIR
from config import CURRENT_REVISION, RUNELITE_HOME, require_current_revision

from config import (
    RSPROX_HOME, create_directories, RSA_KEY_FILE, JavConfig,
)
from net.crypto import load_or_generate_rsa_key, get_modulus_hex
from net.http_server import HttpServer
from net.world_list import WorldList

logger = logging.getLogger("rsprox.main")


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    logging.getLogger("rsprox.input").setLevel(logging.DEBUG)
    logging.getLogger("rsprox.gameserver.js5").setLevel(logging.WARNING)


async def start_server(cache_dir: str, revision: int = CURRENT_REVISION):
    """
    Start the game server. Client connection is handled by rsprox.
    """
    require_current_revision(revision)
    from game_server import OsrsServer

    # 1. RSA key — rsprox re-encrypts login with this modulus
    rsa_key = load_or_generate_rsa_key(RSA_KEY_FILE)
    modulus = get_modulus_hex(rsa_key)
    logger.info(f"RSA modulus: {modulus[:32]}...")
    # Write modulus for reference (proxy-targets.yaml needs it)
    modulus_file = RSPROX_HOME / "modulus.txt"
    modulus_file.write_text(modulus)

    # 2. Start the game server (JS5 + login + tick loop)
    game_port = 43594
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

    logger.info("=" * 50)
    logger.info("RSProx-Py SERVER")
    logger.info(f"  Game server: 0.0.0.0:{game_port}")
    logger.info(f"  Revision:    {revision}")
    logger.info(f"  Cache:       {cache_path}")
    logger.info("  Launch the client via rsprox (select rsprox-py target)")
    logger.info("=" * 50)

    return game_server

def create_proxy_http_server(config_path: Path, revision: int) -> HttpServer:
    host = "127.0.0.1"
    port = 43595
    config = JavConfig.from_file(config_path)
    if config.get_revision() != revision or config.get_param(17) is None:
        raise ValueError("jav_config must match --revision and contain param=17")
    config = (
        config.replace_codebase(f"http://{host}/")
        .replace_param(17, f"http://{host}:{port}/worldlist.ws")
        .replace_param(12, "1")
    )
    worlds = WorldList.create_private_server(server_host=host, world_name="Python_RS")

    class WorldListProvider:
        def get(self):
            return worlds

    return HttpServer(config, WorldListProvider(), host, port, localize_worlds=False)


def run_server(cache_dir: str, revision: int = CURRENT_REVISION, jav_config_path: Path | None = None,
               *, browser_port=None, scene_dir=None):
    """Start the game server and wait for rsprox to connect clients."""
    require_current_revision(revision)
    setup_logging()
    http = create_proxy_http_server(jav_config_path, revision) if jav_config_path else None
    create_directories()

    if cache_dir is None:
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

    # Suppress harmless WinError 10054 tracebacks on Windows
    _default_handler = loop.get_exception_handler() or loop.default_exception_handler
    def _quiet_connection_reset(loop, context):
        exc = context.get("exception")
        if isinstance(exc, ConnectionResetError):
            return
        _default_handler(context)
    loop.set_exception_handler(_quiet_connection_reset)

    game_server = None
    browser = None
    try:
        game_server = loop.run_until_complete(start_server(cache_dir, revision))
        if game_server:
            if browser_port is not None:
                from net.browser_server import start_browser
                browser = loop.run_until_complete(start_browser(
                    browser_port, game_server.port, int(get_modulus_hex(game_server.rsa_key), 16),
                    scene_dir, game_server.game, cache_dir=Path(cache_dir) if scene_dir is None else None,
                ))
            if http:
                loop.run_until_complete(http.start())
            logger.info("Press Ctrl+C to stop.")
            loop.run_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
    finally:
        if browser is not None:
            browser.close()
            loop.run_until_complete(browser.wait_closed())
        if game_server is not None:
            svc = getattr(game_server, "account_saving_service", None)
            if svc is not None:
                for session in list(game_server._players.values()):
                    if getattr(session, "fully_ready", False):
                        svc.save(session)
        if http:
            loop.run_until_complete(http.stop())
        loop.close()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="RSProx-Py: OSRS Game Server")
    parser.add_argument("--cache", type=str, default=None,
                        help="Path to OSRS cache directory")
    parser.add_argument("--revision", type=int, choices=(CURRENT_REVISION,), default=CURRENT_REVISION,
                        help="Game revision")
    parser.add_argument("--jav-config", type=Path,
                        help="Serve a local jav_config and world list for the RSProx target")
    parser.add_argument("--browser-port", type=int, help="Serve the standalone browser on localhost")
    parser.add_argument("--scene-dir", type=Path,
                        help="Use pre-exported browser assets instead of building squares on demand")
    args = parser.parse_args()

    run_server(args.cache, args.revision, args.jav_config,
               browser_port=args.browser_port, scene_dir=args.scene_dir)


if __name__ == "__main__":
    main()
