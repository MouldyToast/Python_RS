"""Reach and normal shot profiles from TSPS WeaponProfile.ts."""

from dataclasses import dataclass

from api.combat.combat_weapon.ascension_crossbows import ASCENSION_CROSSBOWS
from api.combat.ranged.crystal_bow import CORRUPTED_FAERDHINEN_ARROWS
from api.combat.ranged.ranged_data import EMPTY_CRYSTAL_BOW_COPIES, SCORCHING_BOW
from engine.game.proj_types import PROJ_ARROW, PROJ_BOLT, PROJ_THROWN, ProjAnimType
from content.items import kings_barrage
from content.items.eclipse_atlatl import ATLATL_DARTS
from content.items.tonalztics_of_ralos import RALOS_IDS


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
    **dict.fromkeys(ATLATL_DARTS, 6),
    # CrystalBow.ts uses 10 for the static and degrading bows.
    **dict.fromkeys((*range(4214, 4224), *range(11748, 11759),
                     4212, 23983, 23985, 24123, *EMPTY_CRYSTAL_BOW_COPIES), 10),
    # Regular and corrupted Gauntlet bows.
    **dict.fromkeys((23855, 23856, 23857, 23901, 23902, 23903), 10),
}


def uses_melee_strength(item_id):
    """WeaponProfiles.rangedDamageSource for the Eclipse atlatl."""
    return item_id in ATLATL_DARTS


ITEM_ATTACK_SPEEDS = {
    **dict.fromkeys(ATLATL_DARTS, 4),
    **dict.fromkeys(CORRUPTED_FAERDHINEN_ARROWS, 5),
    SCORCHING_BOW: 5,
}


_RANGED_PROFILES = {
    "SHORTBOW": ("standard", 2702),
    "LONGBOW": ("standard", 2700),
    "CROSSBOW": ("heavy", 2695),
    "KARILS_CROSSBOW": ("heavy", 2695),
    "BALLISTA": ("heavy", 2695),
    "BLOWPIPE": ("light", 2696),
    "KNIFE": ("light", 2696),
    "DART": ("light", 2696),
    "JAVELIN": ("heavy", 2696),
    "OBBY_RINGS": ("standard", 2696),
    "THROWNAXE": ("light", 2702),  # RangedCombatMethod's default launch sound
    "CHINCHOMPA": ("heavy", 2696),
}
_ITEM_LAUNCH_SOUNDS = {
    27610: 6797, 27612: 6797,  # Venator bow
    SCORCHING_BOW: 2702,
    **dict.fromkeys(CORRUPTED_FAERDHINEN_ARROWS, 2702),
    **dict.fromkeys(ATLATL_DARTS, 2696),
}


def ranged_launch_profile(item_id, interface, fallback_sound):
    defence_type, sound = _RANGED_PROFILES.get(interface, ("standard", fallback_sound))
    profile_item = VENATOR_BOW_ALIASES.get(item_id, item_id)
    return defence_type, _ITEM_LAUNCH_SOUNDS.get(profile_item, sound)


def bolt_effect_chance_multiplier(item_id, interface):
    """TSPS crossbow profiles opt into bolt effects; Ascension halves their chance."""
    if item_id == ASCENSION_CROSSBOWS:
        return 0.5
    return 1 if interface == "CROSSBOW" else 0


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
    landing_offset: int | None = None

    def hit_delay(self, distance):
        return self.hit_base + (self.hit_distance_offset + distance) // self.hit_divisor


_SHORTBOW_SHOT = RangedShotProfile(PROJ_ARROW._replace(angle=16, progress=64), 100)
_CROSSBOW_SHOT = RangedShotProfile(PROJ_BOLT, 96)
_THROWN_PROJECTILE = PROJ_THROWN._replace(angle=16, progress=64)
_DART_SHOT = RangedShotProfile(_THROWN_PROJECTILE._replace(start_height=142), 100,
                               hit_distance_offset=0)
_STAKE_SHOT = RangedShotProfile(_THROWN_PROJECTILE, 100)
_VENATOR_SHOT = RangedShotProfile(
    ProjAnimType(start_height=156, end_height=146, delay=31, angle=255,
                length_adjustment=15, progress=11, step_multiplier=2),
    launch_height=0, travel_graphic=2291, launch_graphic=2289,
    hit_base=0, hit_distance_offset=23, hit_divisor=15,
)


_REGISTERED_SHOTS = {
    "arrow": _SHORTBOW_SHOT, "bolt": _CROSSBOW_SHOT, "thrown": _DART_SHOT,
    "blowpipe": _DART_SHOT,
}
_ITEM_SHOTS = {
    **dict.fromkeys(VENATOR_BOW_ALIASES, _VENATOR_SHOT),
    **dict.fromkeys(ATLATL_DARTS, RangedShotProfile(PROJ_ARROW, 100, travel_graphic=2795)),
    **dict.fromkeys(RALOS_IDS, RangedShotProfile(
        _THROWN_PROJECTILE, 100, hit_distance_offset=0)),
    kings_barrage.KINGS_BARRAGE: RangedShotProfile(
        kings_barrage.PROJECTILE, 96, travel_graphic=kings_barrage.PROJECTILE_ID,
        landing_offset=kings_barrage.LANDING_OFFSET),
    33716: _STAKE_SHOT,
}


def registered_shot_profile(item_id, projectile_type):
    return _ITEM_SHOTS.get(item_id, _REGISTERED_SHOTS[projectile_type])
