# OpenRune-Server: engine/game/src/main/kotlin/org/rsmod/game/movement/MoveSpeed.kt
from enum import Enum


class MoveSpeed(Enum):
    Stationary = 127
    Crawl = 0
    Walk = 1
    Run = 2

    @property
    def steps(self) -> int:
        return self.value

    @property
    def process_route_destination(self) -> bool:
        return MoveSpeed.Crawl.steps <= self.steps <= MoveSpeed.Run.steps
