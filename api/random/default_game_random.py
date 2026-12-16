from random import Random

from api.random.game_random import GameRandom


class DefaultGameRandom(GameRandom):
    def __init__(self, seed: int | Random | None = None):
        self._random = seed if isinstance(seed, Random) else Random(seed)

    def _next_int(self, start: int, stop: int) -> int:
        return self._random.randrange(start, stop)

    def random_double(self) -> float:
        return self._random.random()
