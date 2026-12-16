# OpenRune-Server: engine/game/src/main/kotlin/org/rsmod/game/queue/QueueCategory.kt
from enum import Enum


class QueueCategory(Enum):
    Soft = 0
    Normal = 1
    Weak = 2
    Strong = 3
    LongAccelerate = 4
    LongDiscard = 5

    @property
    def id(self) -> int:
        return self.value
