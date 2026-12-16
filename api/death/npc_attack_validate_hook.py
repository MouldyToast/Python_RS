from dataclasses import dataclass
from enum import Enum, auto
from typing import Protocol


class NpcAttackValidateResult(Enum):
    PASS = auto()
    BYPASS_SINGLE_WAY_PVN_RESTRICTION = auto()


@dataclass(frozen=True)
class Deny:
    message: str


class NpcAttackValidateHook(Protocol):
    stops_approach: bool = False

    def validate(self, player, npc) -> NpcAttackValidateResult | Deny: ...
