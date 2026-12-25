"""Start Python_RS with the standalone browser client."""

import argparse
import asyncio
import gc
import logging
from pathlib import Path

from api.cache.cache_installer import prepare_cache
from config import create_directories
from main import setup_logging, start_server
from net.browser_server import serve_browser
from net.crypto import get_modulus_hex


async def run(cache, port, scene_dir, asset_workers=2, *, probe=None):
    create_directories()
    cache = await asyncio.to_thread(prepare_cache, cache)
    server = await start_server(str(cache))
    if not server:
        return
    gc_thresholds = gc.get_threshold()
    try:
        # Each NPC snapshot temporarily allocates records and zone sets for
        # the world. Give that batch room to finish before triggering GC.
        # Keep cyclic collection enabled and retain the older-generation settings.
        gc.set_threshold(max(gc_thresholds[0], 100_000), *gc_thresholds[1:])
        async with serve_browser(
            port, server.port, int(get_modulus_hex(server.rsa_key), 16),
            scene_dir, server.game, cache_dir=cache, asset_workers=asset_workers, probe=probe,
        ) as browser:
            if probe:
                probe.ready(port, server.game, asset_workers)
            try:
                await browser.wait_closed()
            finally:
                if probe:
                    await probe.drain()
    finally:
        try:
            await server.stop()
        finally:
            gc.set_threshold(*gc_thresholds)


def main():
    parser = argparse.ArgumentParser(description="Start Python_RS with WebGL")
    parser.add_argument("--cache", type=Path,
                        help="Path to OSRS cache directory (default: project cache/)")
    parser.add_argument("--browser-port", type=int, default=8080)
    parser.add_argument("--scene-dir", type=Path)
    parser.add_argument("--asset-workers", type=int, default=2,
                        help="Number of browser asset delivery threads (default: 2)")
    parser.add_argument("--profile-assets", action="store_true",
                        help="Log browser asset queue and worker times")
    args = parser.parse_args()
    if args.asset_workers < 1:
        parser.error("--asset-workers must be at least 1")
    setup_logging()
    if args.profile_assets:
        logging.getLogger("net.browser_server.assets").setLevel(logging.DEBUG)
    try:
        asyncio.run(run(args.cache, args.browser_port, args.scene_dir, args.asset_workers))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
