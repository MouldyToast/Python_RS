from dataclasses import dataclass

from engine.utils_bits.bits import int32


@dataclass(frozen=True, slots=True)
class ObjEntity:
    packed: int

    ID_BIT_COUNT = 16
    COUNT_BIT_COUNT = 32
    SCOPE_BIT_COUNT = 2
    ID_BIT_OFFSET = 0
    COUNT_BIT_OFFSET = ID_BIT_COUNT
    SCOPE_BIT_OFFSET = COUNT_BIT_OFFSET + COUNT_BIT_COUNT
    ID_BIT_MASK = (1 << ID_BIT_COUNT) - 1
    COUNT_BIT_MASK = (1 << COUNT_BIT_COUNT) - 1
    SCOPE_BIT_MASK = (1 << SCOPE_BIT_COUNT) - 1

    @classmethod
    def from_parts(cls, id: int, count: int, scope: int) -> "ObjEntity":
        if not 0 <= id <= cls.ID_BIT_MASK:
            raise ValueError(f"Invalid obj id {id}")
        if not 0 < count <= 0x7FFFFFFF:
            raise ValueError(f"Invalid obj count {count}")
        if not 0 <= scope <= cls.SCOPE_BIT_MASK:
            raise ValueError(f"Invalid obj scope {scope}")
        return cls(id | (count << cls.COUNT_BIT_OFFSET) | (scope << cls.SCOPE_BIT_OFFSET))

    @property
    def id(self) -> int:
        return self.packed & self.ID_BIT_MASK

    @property
    def count(self) -> int:
        return int32((self.packed >> self.COUNT_BIT_OFFSET) & self.COUNT_BIT_MASK)

    @property
    def scope(self) -> int:
        return (self.packed >> self.SCOPE_BIT_OFFSET) & self.SCOPE_BIT_MASK

    def copy(self, id=None, count=None, scope=None) -> "ObjEntity":
        return self.from_parts(self.id if id is None else id, self.count if count is None else count,
                               self.scope if scope is None else scope)

    def __iter__(self):
        return iter((self.id, self.count, self.scope))

    def __str__(self):
        return f"ObjectEntity(id={self.id}, count={self.count}, scope={self.scope})"
