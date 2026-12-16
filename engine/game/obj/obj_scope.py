from enum import IntEnum


class ObjScope(IntEnum):
    Temp = 0
    Perm = 1
    Private = 2

    @property
    def id(self) -> int:
        return self.value
