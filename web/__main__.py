"""Start Python_RS with the standalone browser client."""

import argparse
import asyncio
from pathlib import Path

from config import create_directories
from main import setup_logging, start_server
from net.browser_server import start_browser
from net.crypto import get_modulus_hex


async def run(cache, port, scene_dir):
    create_directories()
    server = await start_server(str(cache))
    if not server:
        return
    try:
        browser = await start_browser(
            port, server.port, int(get_modulus_hex(server.rsa_key), 16),
            scene_dir, server.game, cache_dir=cache if scene_dir is None else None,
        )
        try:
            await browser.wait_closed()
        finally:
            browser.close()
            await browser.wait_closed()
    finally:
        try:
            session_saver = server.game.account_saving_service
            for session in list(server.game._players.values()):
                if session.fully_ready:
                    session_saver.save(session)
        finally:
            await server.stop()


def main():
    parser = argparse.ArgumentParser(description="Start Python_RS with WebGL")
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--browser-port", type=int, default=8080)
    parser.add_argument("--scene-dir", type=Path)
    args = parser.parse_args()
    setup_logging()
    try:
        asyncio.run(run(args.cache, args.browser_port, args.scene_dir))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
