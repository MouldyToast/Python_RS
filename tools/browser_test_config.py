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


def cached_chromium():
    return Path.home() / ".cache" / "python-rs" / "chromium-149.0.0" / "chromium"


def install_linux_chromium():
    """Explicit fallback for Linux runners without a usable system or Playwright browser."""
    import platform
    import subprocess
    from tempfile import TemporaryDirectory

    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise SystemExit("Use python -m playwright install chromium on this platform.")
    executable = cached_chromium()
    if not executable.exists():
        directory = executable.parent
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with TemporaryDirectory(dir=directory) as build:
            subprocess.run(["npm", "install", "--prefix", build, "--ignore-scripts",
                            "--no-audit", "--no-fund", "@sparticuz/chromium@149.0.0"],
                           cwd=build, check=True)
            subprocess.run(["node", "--input-type=module", "-e",
                            "import chrome from '@sparticuz/chromium'; await chrome.executablePath()"],
                           cwd=build, env={**os.environ, "TMPDIR": str(directory)}, check=True)
    subprocess.run([str(executable), "--version"], check=True)
    print(executable)


if __name__ == "__main__":
    install_linux_chromium()
