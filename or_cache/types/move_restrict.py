# OpenRune-Server: or-cache/src/main/kotlin/dev/openrune/types/MoveRestrict.kt
from enum import Enum


class MoveRestrict(Enum):
    Normal = 0
    Blocked = 1
    BlockedNormal = 2
    Indoors = 3
    Outdoors = 4
    NoMove = 5
    PassThru = 6
    NoClip = 7

    @property
    def id(self) -> int:
        return self.value
