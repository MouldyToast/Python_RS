"""Reach and normal shot profiles from TSPS WeaponProfile.ts."""

from dataclasses import dataclass

from api.combat.combat_weapon.ascension_crossbows import ASCENSION_CROSSBOWS
from api.combat.ranged.ranged_data import EMPTY_CRYSTAL_BOW_COPIES
from engine.game.proj_types import PROJ_ARROW, ProjAnimType


VENATOR_BOW_ALIASES = {30434: 27610, 30436: 27612}

# WeaponProfile.ts interface reach. The item overrides also include the
# loaded EclipseAtlatl and Weapons.Gauntlet profiles.
_RANGED_INTERFACE_DISTANCES = {
    "SHORTBOW": 7, "LONGBOW": 10, "CROSSBOW": 7, "KARILS_CROSSBOW": 8,
    "BLOWPIPE": 5, "KNIFE": 4, "DART": 3, "JAVELIN": 5, "OBBY_RINGS": 7,
    "THROWNAXE": 4, "BALLISTA": 9, "DARK_BOW": 10,
}
_RANGED_ITEM_DISTANCES = {
    ASCENSION_CROSSBOWS: 6,
    29000: 6, 29851: 6,  # Eclipse atlatl
    # CrystalBow.ts uses 10 for the static and degrading bows.
    **dict.fromkeys((*range(4214, 4224), *range(11748, 11759),
                     4212, 23983, 23985, 24123, *EMPTY_CRYSTAL_BOW_COPIES), 10),
    # Regular and corrupted Gauntlet bows.
    **dict.fromkeys((23855, 23856, 23857, 23901, 23902, 23903), 10),
}


def ranged_attack_distance(item_id, interface, cache_distance):
    item_distance = _RANGED_ITEM_DISTANCES.get(item_id)
    if item_distance is not None:
        return item_distance
    if cache_distance > 0:
        return cache_distance
    return _RANGED_INTERFACE_DISTANCES.get(interface, 6)


@dataclass(frozen=True)
class RangedShotProfile:
    projectile: ProjAnimType
    launch_height: int
    travel_graphic: int | None = None
    launch_graphic: int | None = None
    hit_base: int = 1
    hit_distance_offset: int = 3
    hit_divisor: int = 6

    def hit_delay(self, distance):
        return self.hit_base + (self.hit_distance_offset + distance) // self.hit_divisor


_SHORTBOW_SHOT = RangedShotProfile(PROJ_ARROW._replace(angle=16, progress=64), 100)
_VENATOR_SHOT = RangedShotProfile(
    ProjAnimType(start_height=156, end_height=146, delay=31, angle=255,
                length_adjustment=15, progress=11, step_multiplier=2),
    launch_height=0, travel_graphic=2291, launch_graphic=2289,
    hit_base=0, hit_distance_offset=23, hit_divisor=15,
)


def standard_ranged_hit_delay(distance):
    """TSPS STANDARD_HIT distance table, before the target turn offset."""
    return _SHORTBOW_SHOT.hit_delay(distance)


def shortbow_shot_profile(item_id):
    return _VENATOR_SHOT if item_id in VENATOR_BOW_ALIASES else _SHORTBOW_SHOT
