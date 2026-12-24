"""
Usage:
    python main.py
"""

import asyncio
import logging
import argparse
from pathlib import Path

from config import (
    CURRENT_REVISION, require_current_revision,
    RSPROX_HOME, create_directories, RSA_KEY_FILE, JavConfig,
)
from api.cache.cache_installer import prepare_cache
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

    cache_path = Path(cache_dir)
    data_file = cache_path / "main_file_cache.dat2"
    if not data_file.is_file():
        logger.error("Cache data file not found: %s", data_file)
        logger.error("Use --cache to specify the path to your OSRS cache files")
        return False

    # 1. RSA key — rsprox re-encrypts login with this modulus
    rsa_key = load_or_generate_rsa_key(RSA_KEY_FILE)
    modulus = get_modulus_hex(rsa_key)
    logger.info(f"RSA modulus: {modulus[:32]}...")
    # Write modulus for reference (proxy-targets.yaml needs it)
    modulus_file = RSPROX_HOME / "modulus.txt"
    modulus_file.write_text(modulus)

    # 2. Start the game server (JS5 + login + tick loop)
    game_port = 43594
    game_server = OsrsServer(
        cache_dir=cache_path,
        host="0.0.0.0",
        port=game_port,
        revision=revision,
        rsa_key=rsa_key,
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


def run_server(cache_dir: str | None, revision: int = CURRENT_REVISION, jav_config_path: Path | None = None):
    """Start the game server and wait for rsprox to connect clients."""
    require_current_revision(revision)
    setup_logging()
    http = create_proxy_http_server(jav_config_path, revision) if jav_config_path else None
    create_directories()

    cache_dir = str(prepare_cache(cache_dir))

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
    try:
        game_server = loop.run_until_complete(start_server(cache_dir, revision))
        if game_server:
            if http:
                loop.run_until_complete(http.start())
            logger.info("Press Ctrl+C to stop.")
            loop.run_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
    finally:
        if game_server:
            loop.run_until_complete(game_server.stop())
        if http:
            loop.run_until_complete(http.stop())
        loop.close()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="RSProx-Py: OSRS Game Server")
    parser.add_argument("--cache", type=str, default=None,
                        help="Path to OSRS cache directory (default: project cache/)")
    parser.add_argument("--revision", type=int, choices=(CURRENT_REVISION,), default=CURRENT_REVISION,
                        help="Game revision")
    parser.add_argument("--jav-config", type=Path,
                        help="Serve a local jav_config and world list for the RSProx target")
    args = parser.parse_args()

    try:
        run_server(args.cache, args.revision, args.jav_config)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
