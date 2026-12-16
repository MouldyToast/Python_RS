"""Ordered occupants of one zone. Equal player state need not mean the same entity."""
from collections import deque

from api.player.player import Player


class ZonePlayerEntryList:
    def __init__(self):
        self.entries: deque[Player] = deque()

    @property
    def size(self) -> int:
        return len(self.entries)

    def add(self, entry: Player) -> None:
        self.entries.append(entry)

    def remove(self, entry: Player) -> bool:
        for index, player in enumerate(self.entries):
            if player is entry:
                del self.entries[index]
                return True
        return False

    def __contains__(self, entry: Player) -> bool:
        return any(player is entry for player in self.entries)

    def is_empty(self) -> bool:
        return not self.entries
