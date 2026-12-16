from time import time_ns
from typing import Annotated

from api.random.core_random import CoreRandom
from api.random.default_game_random import DefaultGameRandom
from api.random.game_random import GameRandom


class RandomModule:
    @staticmethod
    def bind(bindings):
        bindings.bind(Annotated[GameRandom, CoreRandom], _core_random_provider)
        bindings.bind(GameRandom, _game_random_provider)


def _game_random_provider() -> GameRandom:
    return DefaultGameRandom(seed=time_ns() // 1_000_000)


def _core_random_provider() -> GameRandom:
    return DefaultGameRandom(seed=time_ns() // 1_000_000)
