from random import shuffle

from engine.game.entity.player_list import PlayerList


class ShuffledPlayerList:
    def __init__(self, player_list: PlayerList):
        self._player_list = player_list
        self._shuffled_slots = list(range(player_list.capacity))

    def shuffle(self) -> None:
        shuffle(self._shuffled_slots)

    def __iter__(self):
        for slot in self._shuffled_slots:
            player = self._player_list[slot]
            if player is not None:
                yield player
