"""Reach and normal shot profiles from TSPS WeaponProfile.ts."""

from dataclasses import dataclass

from api.combat.combat_weapon.ascension_crossbows import ASCENSION_CROSSBOWS
from api.combat.ranged.crystal_bow import BOW_OF_FAERDHINEN_ARROWS
from api.combat.ranged.ranged_data import (
    ECHO_VENATOR_BOW, ECHO_VENATOR_BOW_UNCHARGED, EMPTY_CRYSTAL_BOW_COPIES,
    SCORCHING_BOW, VENATOR_BOW, VENATOR_BOWS, VENATOR_BOW_UNCHARGED,
)
from engine.game.proj_types import PROJ_ARROW, PROJ_BOLT, PROJ_THROWN, ProjAnimType
from content.items import kings_barrage
from content.items.eclipse_atlatl import ATLATL_DARTS
from content.items.tonalztics_of_ralos import RALOS_IDS


VENATOR_BOW_ALIASES = {
    ECHO_VENATOR_BOW: VENATOR_BOW,
    ECHO_VENATOR_BOW_UNCHARGED: VENATOR_BOW_UNCHARGED,
}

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
    **dict.fromkeys(BOW_OF_FAERDHINEN_ARROWS, 5),
    SCORCHING_BOW: 5,
}


_RANGED_PROFILES = {
    "SHORTBOW": ("standard", 2702),
    "LONGBOW": ("standard", 2700),
    "DARK_BOW": ("standard", 2700),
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
    VENATOR_BOW: 6797, VENATOR_BOW_UNCHARGED: 6797,
    SCORCHING_BOW: 2702,
    **dict.fromkeys(BOW_OF_FAERDHINEN_ARROWS, 2702),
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
    speed: int | None = None

    def hit_delay(self, distance):
        return self.hit_base + (self.hit_distance_offset + distance) // self.hit_divisor

    def projectile_end(self, distance, landing_ticks):
        if self.landing_offset is not None:
            return self.landing_offset + 30 * landing_ticks
        projectile = self.projectile
        if projectile.step_multiplier is not None:
            return projectile.delay + projectile.length_adjustment + projectile.step_multiplier * distance
        return self.speed if self.speed is not None else projectile.delay + 1


_SHORTBOW_SHOT = RangedShotProfile(PROJ_ARROW._replace(angle=16, progress=64), 100)
_CROSSBOW_SHOT = RangedShotProfile(PROJ_BOLT, 96)
_DARK_BOW_SECOND_SHOT = RangedShotProfile(
    ProjAnimType(start_height=192, end_height=124, delay=41, angle=16,
                length_adjustment=14, progress=64, step_multiplier=10),
    100, hit_distance_offset=2, hit_divisor=3,
)
_BALLISTA_SHOT = RangedShotProfile(
    ProjAnimType(start_height=155, end_height=177, delay=42, angle=14,
                length_adjustment=2, progress=120, step_multiplier=3),
    100, hit_base=2, hit_distance_offset=1,
)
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
    **dict.fromkeys(VENATOR_BOWS, _VENATOR_SHOT),
    **dict.fromkeys(ATLATL_DARTS, RangedShotProfile(PROJ_ARROW, 100, travel_graphic=2795)),
    **dict.fromkeys(RALOS_IDS, RangedShotProfile(
        _THROWN_PROJECTILE, 100, hit_distance_offset=0)),
    kings_barrage.KINGS_BARRAGE: RangedShotProfile(
        kings_barrage.PROJECTILE, 96, travel_graphic=kings_barrage.PROJECTILE_ID,
        landing_offset=kings_barrage.LANDING_OFFSET),
    33716: _STAKE_SHOT,
}


@dataclass(frozen=True)
class RangedWeaponProfile:
    shots: tuple[RangedShotProfile, ...]
    ammo_required: int = 1
    double_start_graphic: bool = False
    single_fire_sound: int | None = None


_INTERFACE_SHOTS = {
    "SHORTBOW": RangedWeaponProfile((_SHORTBOW_SHOT,)),
    "LONGBOW": RangedWeaponProfile((_SHORTBOW_SHOT,)),
    "CROSSBOW": RangedWeaponProfile((_CROSSBOW_SHOT,)),
    "DARK_BOW": RangedWeaponProfile(
        (_SHORTBOW_SHOT, _DARK_BOW_SECOND_SHOT), ammo_required=2,
        double_start_graphic=True, single_fire_sound=3734,
    ),
    "BALLISTA": RangedWeaponProfile((_BALLISTA_SHOT,)),
}


def ranged_profile(item_id, interface, projectile_type=None):
    item_profile = _ITEM_SHOTS.get(item_id)
    if item_profile is not None:
        return RangedWeaponProfile((item_profile,))
    profile = _INTERFACE_SHOTS.get(interface)
    if profile is not None:
        return profile
    registered = _REGISTERED_SHOTS.get(projectile_type)
    return RangedWeaponProfile((registered,)) if registered is not None else None
