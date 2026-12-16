"""Packed scenery identity, independent of its position."""
from dataclasses import dataclass
from typing import ClassVar


@dataclass(frozen=True, slots=True)
class LocEntity:
    packed: int

    ID_BIT_COUNT = 24
    SHAPE_BIT_COUNT = 5
    ANGLE_BIT_COUNT = 2
    ID_BIT_OFFSET = 0
    SHAPE_BIT_OFFSET = ID_BIT_COUNT
    ANGLE_BIT_OFFSET = SHAPE_BIT_OFFSET + SHAPE_BIT_COUNT
    ID_BIT_MASK = (1 << ID_BIT_COUNT) - 1
    SHAPE_BIT_MASK = (1 << SHAPE_BIT_COUNT) - 1
    ANGLE_BIT_MASK = (1 << ANGLE_BIT_COUNT) - 1
    NULL: ClassVar["LocEntity"]

    @classmethod
    def from_parts(cls, id: int, shape: int, angle: int) -> "LocEntity":
        if not 0 <= id <= cls.ID_BIT_MASK:
            raise ValueError(f"Invalid loc id {id}")
        if not 0 <= shape <= cls.SHAPE_BIT_MASK:
            raise ValueError(f"Invalid loc shape {shape}")
        if not 0 <= angle <= cls.ANGLE_BIT_MASK:
            raise ValueError(f"Invalid loc angle {angle}")
        return cls(id | (shape << cls.SHAPE_BIT_OFFSET) | (angle << cls.ANGLE_BIT_OFFSET))

    @property
    def id(self) -> int:
        return self.packed & self.ID_BIT_MASK

    @property
    def shape(self) -> int:
        return (self.packed >> self.SHAPE_BIT_OFFSET) & self.SHAPE_BIT_MASK

    @property
    def angle(self) -> int:
        return (self.packed >> self.ANGLE_BIT_OFFSET) & self.ANGLE_BIT_MASK

    def copy(self, *, id=None, shape=None, angle=None) -> "LocEntity":
        return self.from_parts(self.id if id is None else id,
                               self.shape if shape is None else shape,
                               self.angle if angle is None else angle)

    def __iter__(self):
        return iter((self.id, self.shape, self.angle))


LocEntity.NULL = LocEntity(-1)
