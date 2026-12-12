"""Prepare the RuneLite browser client from an existing revision 239 cache."""
from pathlib import Path
import shutil
import subprocess
import sys

from browser_runelite.build import build

CACHE_DIR = Path(__file__).resolve().parent / ".runelite-offline" / "cache"


def main():
    for filename in ("main_file_cache.dat2", "main_file_cache.idx255"):
        if not (CACHE_DIR / filename).is_file():
            raise SystemExit(
                f"Missing {filename} in {CACHE_DIR}. Set CACHE_DIR in this file "
                "to your extracted revision 239 cache folder."
            )

    for command in ("java", "javac"):
        if shutil.which(command) is None:
            raise SystemExit(f"Install a JDK 11 or newer and add its bin folder to PATH ({command} is missing).")

    subprocess.run(
        [sys.executable, "-m", "pip", "install", "websockets>=14", "cryptography"],
        check=True,
    )
    keys = CACHE_DIR / "xtea.json"
    print("Preparing browser assets from", CACHE_DIR, flush=True)
    build(CACHE_DIR, None, ["javac", "--release", "11"], keys if keys.is_file() else None)
    print("Setup complete. Run main_browser_runelite.py to start the server.")


if __name__ == "__main__":
    main()
