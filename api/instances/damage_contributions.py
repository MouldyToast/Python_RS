"""Per-player damage for private encounter kill times (OpenRune DamageContributions)."""

_INT_MAX = 2**31 - 1


class DamageContributions:
    def __init__(self):
        self._entries = {}

    @property
    def is_empty(self):
        return not self._entries

    def clear(self):
        self._entries.clear()

    def record_player(self, username, damage):
        if damage > 0:
            key = username.lower()
            self._entries[key] = min(_INT_MAX, self._entries.get(key, 0) + damage)

    def damage_by_player(self, username):
        return self._entries.get(username.lower(), 0)
