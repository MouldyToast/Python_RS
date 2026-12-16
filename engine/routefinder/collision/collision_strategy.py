# OpenRune-Server: engine/routefinder/src/main/kotlin/org/rsmod/routefinder/collision/CollisionStrategy.kt
from collections.abc import Callable
from dataclasses import dataclass
from typing import ClassVar

from engine.routefinder.flag.collision_flag import BLOCK_WALK, ROOF


@dataclass(frozen=True, slots=True)
class CollisionStrategy:
    """A tile predicate shared by step validation and route search."""

    can_move: Callable[[int, int], bool]
    Normal: ClassVar["CollisionStrategy"]
    NoClip: ClassVar["CollisionStrategy"]
    Blocked: ClassVar["CollisionStrategy"]
    Indoors: ClassVar["CollisionStrategy"]
    Outdoors: ClassVar["CollisionStrategy"]
    LineOfSight: ClassVar["CollisionStrategy"]


def _line_of_sight(tile: int, mask: int) -> bool:
    # Both nine-bit wall/loc layers map to the same projectile layer.
    movement = (mask & 0x1FF) << 9
    route = (mask & (0x1FF << 22)) >> 13
    return tile & (movement | route) == 0


CollisionStrategy.Normal = CollisionStrategy(lambda tile, mask: tile & mask == 0)
CollisionStrategy.NoClip = CollisionStrategy(lambda tile, mask: True)
CollisionStrategy.Blocked = CollisionStrategy(
    lambda tile, mask: tile & (mask & ~BLOCK_WALK) == 0 and tile & BLOCK_WALK != 0
)
CollisionStrategy.Indoors = CollisionStrategy(lambda tile, mask: tile & mask == 0 and tile & ROOF != 0)
CollisionStrategy.Outdoors = CollisionStrategy(lambda tile, mask: tile & (mask | ROOF) == 0)
CollisionStrategy.LineOfSight = CollisionStrategy(_line_of_sight)
