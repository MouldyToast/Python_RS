from time import time_ns
from typing import Annotated

from api.random.core_random import CoreRandom
from api.random.default_game_random import DefaultGameRandom
from api.random.game_random import GameRandom
from engine.module.injector import Provider, inject


class RandomModule:
    @staticmethod
    def bind(bindings):
        bindings.bind_provider(Annotated[GameRandom, CoreRandom], CoreRandomProvider)
        bindings.bind_provider(GameRandom, GameRandomProvider)


@inject
class GameRandomProvider(Provider[GameRandom]):
    def get(self) -> GameRandom:
        return DefaultGameRandom(seed=time_ns() // 1_000_000)


@inject
class CoreRandomProvider(Provider[GameRandom]):
    def get(self) -> GameRandom:
        return DefaultGameRandom(seed=time_ns() // 1_000_000)
