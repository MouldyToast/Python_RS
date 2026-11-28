"""api/account/character/character_repository.py — storage boundary.

rsmod equivalent: CharacterAccountRepository.kt — minus everything the
offline single-player case doesn't have (accounts table, password
hashes, realms, connection pooling). Backend DECIDED (persistence arc,
2026-07-17): one JSON file per player. Rationale recorded in the arc
session: single reader/writer, no cross-character queries, the
segment-shaped Player.to_save_dict() serializes directly, saves stay
hand-inspectable, and even rsmod's SQLite stores the irregular part
(varps) as JSON TEXT. Swapping to a sqlite3 mirror later is a
contained rewrite of THIS file only — nothing above the repository
knows the backend.

Layout: <save_dir>/<sanitized_username>.json
  - username is the save key (settled contract); sanitized to a safe
    filename (lowercased, spaces → _, [a-z0-9_-] kept). OSRS-legal
    names collide only if they differ by case/spacing — same account
    in practice.
  - writes are atomic: dump to <name>.json.tmp then os.replace(), so
    a crash mid-save leaves the previous save intact, never a torn
    file.

JSON key coercion (the repository owns it — settled in player.py's
contract notes): JSON stringifies int dict keys, so load() coerces
varps back to {int: int}. The other maps are immune: stats/worn are
row LISTS, obj_charges and saved_autocast keys are already strings.
"""

import json
import os

_SAFE_CHARS = set("abcdefghijklmnopqrstuvwxyz0123456789_-")


def _sanitize(username):
    """Username → filesystem-safe save key (lowercase, spaces → _)."""
    key = "".join(c if c in _SAFE_CHARS else "_"
                  for c in username.lower().replace(" ", "_"))
    if not key.strip("_"):
        raise ValueError(f"username {username!r} sanitizes to nothing")
    return key


class CharacterRepository:
    """Load/save Player save dicts as per-player JSON files."""

    def __init__(self, save_dir):
        self.save_dir = save_dir

    def _path(self, username):
        return os.path.join(self.save_dir, _sanitize(username) + ".json")

    def exists(self, username):
        return os.path.exists(self._path(username))

    def load(self, username):
        """Save dict for username, or None if no save exists (new
        character — the applier no-ops and login defaults stand)."""
        path = self._path(username)
        if not os.path.exists(path):
            return None
        with open(path, "r") as f:
            d = json.load(f)
        if d.get("varps") is not None:
            d["varps"] = {int(k): v for k, v in d["varps"].items()}
        return d

    def save(self, username, save_dict):
        """Atomically write save_dict as the player's save file."""
        os.makedirs(self.save_dir, exist_ok=True)
        path = self._path(username)
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(save_dict, f, indent=2)
        os.replace(tmp, path)

    def load_password_hash(self, username):
        """Stored password hash for username, or None if there is no save
        file or the save predates password auth. Reads only the hash — the
        rest of the (possibly large) save dict is not loaded/coerced."""
        try:
            path = self._path(username)
            if not os.path.exists(path):
                return None
            with open(path, "r") as f:
                d = json.load(f)
        except (OSError, ValueError):
            return None
        return d.get("password_hash")
