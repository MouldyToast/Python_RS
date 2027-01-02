import json
import os

_SAFE_CHARS = set("abcdefghijklmnopqrstuvwxyz0123456789_-")


def account_key(username):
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
        return os.path.join(self.save_dir, account_key(username) + ".json")

    def saved_usernames(self):
        """Read display spellings once at world startup, without loading character state."""
        if not os.path.isdir(self.save_dir):
            return
        with os.scandir(self.save_dir) as entries:
            for entry in entries:
                if not entry.name.endswith(".json") or not entry.is_file():
                    continue
                key = entry.name[:-5]
                try:
                    with open(entry.path, encoding="utf-8") as file:
                        data = json.load(file)
                    name = data.get("username") if isinstance(data, dict) else None
                    if isinstance(name, str) and account_key(name) == key:
                        yield name
                        continue
                except (OSError, ValueError):
                    pass
                yield key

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
