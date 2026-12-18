from dataclasses import dataclass
from typing import Optional, Tuple

__all__ = [
    "BookFx",
    "HOME_JUMP_OFFSET",
    "HOME_STAGES",
    "SpellTeleport",
    "TELEPORT_ACTION_DELAY",
    "TELEPORT_SOUND",
]


@dataclass(frozen=True)
class SpellTeleport:
    sym: str
    x: int
    z: int
    level: int = 0
    alt: Optional[Tuple[int, int, int]] = None
    alt_varbit: Optional[int] = None
    consume_sym: Optional[str] = None
    consume_msg: Optional[str] = None
    landing_radius: int = 2

    def destination(self, session, op):
        if op == 2:
            return self.alt
        alternate_first = self.alt_varbit is not None and session.varps.get_varbit(self.alt_varbit) == 1
        if op == (3 if alternate_first else 1):
            return self.x, self.z, self.level
        return None


@dataclass(frozen=True)
class BookFx:
    anim: int
    spotanim: int
    spotanim_height: int
    jump_delay: int
    end_anim: Optional[int] = None


TELEPORT_SOUND = 200
TELEPORT_ACTION_DELAY = 5

HOME_STAGES = {
    0: (4847, 800, 193),
    5: (4850, 801, 196),
    8: (4853, 802, 194),
    11: (4855, 803, 195),
    14: (4857, 804, None),
}
HOME_JUMP_OFFSET = 16
