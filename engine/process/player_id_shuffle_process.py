"""OpenRune PlayerIdShuffleProcess and ShuffledPlayerList."""

from random import Random

from net.player_registry import PROTOCOL_CAPACITY


class PlayerIdShuffleProcess:
    def __init__(self):
        self._random = Random()
        self._slots = list(range(1, PROTOCOL_CAPACITY))
        self._next_shuffle = 0

    def process(self):
        self._next_shuffle -= 1
        if self._next_shuffle <= 0:
            self._next_shuffle = self._random.randint(100, 150)
            self._random.shuffle(self._slots)

    def active_players(self, players):
        # A new occupant inherits the slot's place until the next shuffle.
        return [
            session for slot in self._slots
            if (session := players.get(slot)) is not None
            and session.logged_in and session.fully_ready
        ]
