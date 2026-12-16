"""NPC slot and visible type at assignment, packed as a signed Kotlin Int."""
from dataclasses import dataclass
from typing import ClassVar

from engine.game.entity.npc_list import NpcList
from engine.utils_bits.bits import int32


@dataclass(frozen=True, slots=True)
class NpcUid:
    packed: int

    SLOT_BIT_COUNT = 16
    TYPE_BIT_COUNT = 16
    SLOT_BIT_MASK = (1 << SLOT_BIT_COUNT) - 1
    TYPE_BIT_MASK = (1 << TYPE_BIT_COUNT) - 1
    NULL: ClassVar["NpcUid"]

    @classmethod
    def from_slot(cls, slot: int, type_id: int) -> "NpcUid":
        if not 0 <= slot <= cls.SLOT_BIT_MASK:
            raise ValueError(f"NPC slot out of range: {slot}")
        if not 0 <= type_id <= cls.TYPE_BIT_MASK:
            raise ValueError(f"NPC type out of range: {type_id}")
        return cls(int32((type_id << cls.SLOT_BIT_COUNT) | slot))

    @property
    def slot_id(self) -> int:
        return self.packed & self.SLOT_BIT_MASK

    @property
    def type(self) -> int:
        return (self.packed >> self.SLOT_BIT_COUNT) & self.TYPE_BIT_MASK

    def resolve(self, npcs: NpcList):
        npc = npcs[self.slot_id]
        return npc if npc is not None and npc.uid == self else None


NpcUid.NULL = NpcUid(-1)
