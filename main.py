"""
RSProx-Py: OSRS game server.

Client launching is handled by rsprox — this process only runs the
game server (JS5 cache + login + game tick loop) on port 43594.

Usage:
    python main.py --cache ~/.runelite/cache --revision 239
"""

import os
import asyncio
import logging
import argparse
from pathlib import Path

from config import DATA_DIR
from config import RUNELITE_HOME

from config import (
    RSPROX_HOME, create_directories, RSA_KEY_FILE,
)
from net.crypto import load_or_generate_rsa_key, get_modulus_hex

logger = logging.getLogger("rsprox.main")


def setup_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    logging.getLogger("rsprox.input").setLevel(logging.DEBUG)
    logging.getLogger("rsprox.gameserver.js5").setLevel(logging.WARNING)


async def start_server(cache_dir: str, revision: int = 239):
    """
    Start the game server. Client connection is handled by rsprox.
    """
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

def run_server(cache_dir: str, revision: int = 239):
    """Start the game server and wait for rsprox to connect clients."""
    setup_logging()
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
    try:
        game_server = loop.run_until_complete(start_server(cache_dir, revision))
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
    parser = argparse.ArgumentParser(description="RSProx-Py: OSRS Game Server")
    parser.add_argument("--cache", type=str, default=None,
                        help="Path to OSRS cache directory")
    parser.add_argument("--revision", type=int, default=239,
                        help="Game revision (default: 239)")
    args = parser.parse_args()

    run_server(args.cache, args.revision)


if __name__ == "__main__":
    main()