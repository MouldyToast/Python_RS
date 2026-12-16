from enum import Enum


class InteractionOp(Enum):
    Op1 = 1
    Op2 = 2
    Op3 = 3
    Op4 = 4
    Op5 = 5

    @property
    def slot(self) -> int:
        return self.value
