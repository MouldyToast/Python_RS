"""One atomic JSON file per normalized character name.

A repository owns a standalone save directory. It indexes numeric identities
once, including persisted IDs from earlier boots. New and legacy accounts
acquire an ID in memory and persist it on their first successful save.
JSON stringifies integer varp keys, so load converts them back to integers.
"""

import json
import os
from pathlib import Path

from api.account.character.character_data import CharacterAccountLoginSegment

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
        self._character_ids: dict[str, int] = {}
        self._allocated: set[int] | None = None
        self._next_id = 1

    def _index_character_ids(self):
        """Read existing allocations once per standalone save directory owner."""
        owners = {}
        for path in Path(self.save_dir).glob("*.json"):
            try:
                with path.open() as source:
                    data = json.load(source)
            except (OSError, ValueError):
                # A broken save still fails on its own normal load.
                continue
            if not isinstance(data, dict) or "character_id" not in data:
                continue
            number = data["character_id"]
            if type(number) is not int or not 0 < number <= 0x7FFFFFFF:
                continue
            # Quarantine both owners of a duplicate without blocking other accounts.
            owners[number] = path.stem if number not in owners else None
        self._character_ids = {key: number for number, key in owners.items() if key is not None}
        self._allocated = set(owners)

    def account_segment(self, username, save_dict) -> CharacterAccountLoginSegment:
        """Reserve an ID for new and legacy characters until the normal atomic save."""
        key = _sanitize(username)
        if self._allocated is None:
            self._index_character_ids()
        number = self._character_ids.get(key)
        if save_dict is not None:
            if "character_id" in save_dict:
                stored = save_dict["character_id"]
                if type(stored) is not int or stored != number:
                    raise ValueError("Invalid or changed saved character ID")
            saved_name = save_dict.get("username")
            if isinstance(saved_name, str) and saved_name and _sanitize(saved_name) == key:
                username = saved_name
        if number is None:
            while self._next_id in self._allocated:
                self._next_id += 1
            if self._next_id > 0x7FFFFFFF:
                raise OverflowError("No available character ID")
            number = self._next_id
            self._allocated.add(number)
            self._character_ids[key] = number
        return CharacterAccountLoginSegment(username, number)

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
