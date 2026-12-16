"""Transient player identity using the low 21 bits of the character UUID."""
from dataclasses import dataclass
from typing import ClassVar

from engine.game.entity.player_list import PlayerList
from engine.utils_bits.bits import int32


@dataclass(frozen=True, slots=True)
class PlayerUid:
    packed: int

    SLOT_BIT_COUNT = 11
    UUID_BIT_COUNT = 21
    SLOT_BIT_MASK = (1 << SLOT_BIT_COUNT) - 1
    UUID_BIT_MASK = (1 << UUID_BIT_COUNT) - 1
    NULL: ClassVar["PlayerUid"]

    @classmethod
    def from_slot(cls, slot: int, uuid: int) -> "PlayerUid":
        if not 0 <= slot <= cls.SLOT_BIT_MASK:
            raise ValueError(f"Player slot out of range: {slot}")
        return cls(int32(((uuid & cls.UUID_BIT_MASK) << cls.SLOT_BIT_COUNT) | slot))

    @property
    def slot_id(self) -> int:
        return self.packed & self.SLOT_BIT_MASK

    @property
    def uuid(self) -> int:
        return (self.packed >> self.SLOT_BIT_COUNT) & self.UUID_BIT_MASK

    def resolve(self, players: PlayerList):
        player = players[self.slot_id]
        return player if player is not None and player.uid == self else None


PlayerUid.NULL = PlayerUid(-1)
