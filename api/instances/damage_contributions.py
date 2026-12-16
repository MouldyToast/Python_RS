"""
api/instances/damage_contributions.py — per-source damage tracking.

Port of OpenRune's game/damage/DamageContributions.kt.  Tracks how much
damage each player (and optionally NPC) dealt during a boss fight, for
kill-time attribution (Wave 4) and future loot attribution.

Adaptations:
  - Player key: lowercase username string (rsprox-py has no UUIDs).
  - NPC key: npc.slot_id int.
  - Keys are ("player", username) / ("npc", index) tuples instead of a
    sealed key hierarchy; insertion order preserved (dict, like their
    LinkedHashMap).
"""
_INT_MAX = 2**31 - 1


class DamageContributions:
    def __init__(self):
        self._entries = {}          # key tuple -> damage int

    # --- OpenRune API parity ------------------------------------------
    @property
    def is_empty(self):
        return not self._entries

    @property
    def size(self):
        return len(self._entries)

    def clear(self):
        self._entries.clear()

    def record_player(self, username, damage):
        if damage <= 0:
            return
        self._record(("player", username.lower()), damage)

    def record_npc(self, npc_index, damage):
        if damage <= 0:
            return
        self._record(("npc", npc_index), damage)

    def damage_by_player(self, username):
        return self._entries.get(("player", username.lower()), 0)

    def damage_by_npc(self, npc_index):
        return self._entries.get(("npc", npc_index), 0)

    def entries(self):
        """[(key_tuple, damage), ...] in insertion order."""
        return list(self._entries.items())

    def sorted_by_damage_descending(self):
        return sorted(self._entries.items(), key=lambda e: e[1], reverse=True)

    def total_damage(self):
        return sum(self._entries.values())

    def top_player(self):
        """(username, damage) of the highest-damage player, or None."""
        players = [(k[1], v) for k, v in self._entries.items() if k[0] == "player"]
        return max(players, key=lambda e: e[1]) if players else None

    def player_usernames(self):
        return [k[1] for k in self._entries if k[0] == "player"]

    def absorb_from(self, other):
        """Merge another tracker's PLAYER entries into this one
        (OpenRune absorbFrom — used when phases hand off)."""
        for key, damage in other.entries():
            if key[0] == "player":
                self._record(key, damage)

    def _record(self, key, damage):
        self._entries[key] = min(_INT_MAX, self._entries.get(key, 0) + damage)
