"""Export rev 243 map squares using the browser render worker's cache loaders."""

import argparse
import asyncio
from pathlib import Path
import re
import struct

from config import default_cache_dir
from net.browser_server import serve_browser


async def export_squares(cache_dir, output, squares):
    script = Path(__file__).with_suffix(".mjs")
    async with serve_browser(0, 0, 1, cache_dir=cache_dir, cache_only=True) as endpoint:
        port = endpoint.sockets[0].getsockname()[1]
        try:
            process = await asyncio.create_subprocess_exec(
                "node", str(script), f"http://127.0.0.1:{port}", str(output),
                *(f"{x},{z}" for x, z in sorted(set(squares))),
            )
        except FileNotFoundError as exc:
            raise OSError("Node.js 22 or newer is required to export scenes") from exc
        return await process.wait()


def export(cache_dir, output, squares):
    return asyncio.run(export_squares(cache_dir, output, squares))


def parse_square(value):
    if not re.fullmatch(r"\d{1,3},\d{1,3}", value):
        raise argparse.ArgumentTypeError("Use map-square coordinates such as 50,50")
    x, z = map(int, value.split(","))
    if not (0 <= x <= 255 and 0 <= z <= 255):
        raise argparse.ArgumentTypeError("Map-square coordinates must be between 0 and 255")
    return x, z


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=default_cache_dir(),
                        help="Path to OSRS cache directory (default: project cache/)")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--square", type=parse_square, action="append", help="Repeat to export multiple squares")
    args = parser.parse_args()
    try:
        status = export(args.cache, args.output, args.square or [(50, 50)])
    except (OSError, ValueError, KeyError, IndexError, struct.error) as exc:
        parser.exit(1, f"Scene export failed: {exc}\n")
    if status:
        parser.exit(1)
    print(f"Wrote {args.output / 'manifest.json'}")


if __name__ == "__main__":
    main()
