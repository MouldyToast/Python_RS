"""Locate the local game cache for browser integration tests."""
import os
from pathlib import Path

from config import DATA_DIR, RUNELITE_HOME


def find_test_cache():
    # Explicit paths must reach the tests even when invalid, so a misconfigured
    # cache fails visibly instead of quietly skipping integration coverage.
    override = os.environ.get("PYTHON_RS_TEST_CACHE")
    if override:
        return Path(override).expanduser()
    root = Path(__file__).resolve().parents[1]
    for directory in (root / ".runelite-offline" / "cache", RUNELITE_HOME / "cache", DATA_DIR / "cache"):
        if (directory / "main_file_cache.dat2").is_file():
            return directory
    return None


TEST_CACHE = find_test_cache()
CACHE_REQUIRED = "Install the game cache in .runelite-offline/cache or set PYTHON_RS_TEST_CACHE"
