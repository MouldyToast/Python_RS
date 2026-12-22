"""
Configuration: paths and jav_config parsing for the offline game server.
"""
import json
import os
from pathlib import Path
from dataclasses import dataclass
from typing import Optional

# ---------------------------------------------------------------------------
# Directory layout
# ---------------------------------------------------------------------------
RSPROX_HOME = Path(os.path.expanduser("~")) / "Python_RS" / "rsprox-py"
RSA_KEY_FILE = RSPROX_HOME / "key.pem"
LOGS_DIR = RSPROX_HOME / "logs"
SAVES_DIR = Path(__file__).resolve().parent / "saves" / "players"
                                                # per-player JSON saves —
                                                # project-local (api/account)

CACHE_DIR = Path(__file__).resolve().parent / "cache"

# Project-local data directory — override with DATA_DIR env var.
# Primary location for npc_spawns.json, music_regions.json,
# rsmod_npcs.toml, prices.js, osrs-dumps/, etc.
DATA_DIR = Path(os.environ.get("DATA_DIR", "")) if os.environ.get("DATA_DIR") \
    else Path(__file__).resolve().parent / "data"

ALL_DIRS = [RSPROX_HOME, LOGS_DIR, SAVES_DIR, DATA_DIR]


def default_cache_dir() -> Path:
    """Prefer the project cache, retaining data/cache for existing installs."""
    fallback = DATA_DIR / "cache"
    for directory in (CACHE_DIR, fallback):
        if (directory / "main_file_cache.dat2").is_file():
            return directory
    return CACHE_DIR


def resolve_dumps_path():
    fallback = Path(__file__).parent / "osrs-dumps"
    override = os.environ.get("OSRS_DUMPS_PATH")
    candidates = (override, DATA_DIR / "osrs-dumps", fallback)
    return next((Path(path) for path in candidates if path and Path(path).is_dir()), fallback)


def data_file_candidates(filename, *, override=None):
    if override:
        yield Path(override)
    yield DATA_DIR / filename
    yield Path(__file__).parent / filename


with Path(__file__).with_name("web").joinpath("game-cache.json").open(encoding="utf-8") as cache_config:
    GAME_CACHE = json.load(cache_config)

CURRENT_REVISION = GAME_CACHE["revision"]
CACHE_ID = GAME_CACHE["cache"]
CACHE_DOWNLOAD_URL = f"https://archive.openrs2.org/caches/runescape/{CACHE_ID}/disk.zip"


def require_cache_snapshot(data, name):
    """Reject stale catalogues when the active game snapshot changes."""
    if (data["revision"], data["cache"]) != (CURRENT_REVISION, CACHE_ID):
        raise ValueError(f"{name} require revision {CURRENT_REVISION}/cache {CACHE_ID}")


def require_current_revision(revision: int) -> None:
    if revision != CURRENT_REVISION:
        raise ValueError(f"Only game revision {CURRENT_REVISION} is supported (got {revision})")

# ── XP rates ───────────────────────────────────────────────────────
# Applied to the XP AWARDED, never to the level thresholds — the xp
# table stays vanilla. Everything routes through
# api/skills/skill_xp.stat_advance, so all 24 skills inherit these
# from one place.
#   XP_RATE            server-wide multiplier
#   XP_RATE_OVERRIDES  {stat_id: float} per-skill tuning
# A per-PLAYER rate also applies (session.xp_rate, default 1.0),
# mirroring rsmod's player.xpRate * player.globalXpRate split.
XP_RATE = 1.0
XP_RATE_OVERRIDES = {}

def create_directories():
    """Create all configuration directories if they don't exist."""
    for d in ALL_DIRS:
        d.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# JavConfig fetching (replaces JavConfig.kt)
# ---------------------------------------------------------------------------
import urllib.request


@dataclass
class JavConfig:
    """Parsed jav_config.ws from the OSRS servers."""
    raw_text: str

    @classmethod
    def fetch(cls, url: str) -> "JavConfig":
        """Download jav_config from a URL."""
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            text = resp.read().decode("latin-1")
        return cls(raw_text=text)

    @classmethod
    def from_file(cls, path) -> "JavConfig":
        """Load jav_config from a local file."""
        with open(path, "r", encoding="latin-1") as f:
            text = f.read()
        return cls(raw_text=text)

    def get_param(self, param_id: int) -> Optional[str]:
        prefix = f"param={param_id}="
        for line in self.raw_text.splitlines():
            if line.startswith(prefix):
                return line[len(prefix):]
        return None

    def get_revision(self) -> int:
        val = self.get_param(25)
        if val is None:
            raise ValueError("jav_config does not contain revision (param=25)")
        return int(val)

    def replace_param(self, param_id: int, new_value: str) -> "JavConfig":
        prefix = f"param={param_id}="
        lines = self.raw_text.splitlines()
        for i, line in enumerate(lines):
            if line.startswith(prefix):
                lines[i] = f"{prefix}{new_value}"
                break
        return JavConfig(raw_text="\n".join(lines))

    def replace_codebase(self, new_codebase: str) -> "JavConfig":
        lines = self.raw_text.splitlines()
        for i, line in enumerate(lines):
            if line.startswith("codebase="):
                lines[i] = f"codebase={new_codebase}"
                break
        return JavConfig(raw_text="\n".join(lines))

    def __str__(self) -> str:
        return self.raw_text
