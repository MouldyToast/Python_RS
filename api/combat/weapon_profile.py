"""Reach, attack animations and shot profiles from the existing WeaponProfile port."""

import json
from dataclasses import dataclass
from pathlib import Path

from engine.game.proj_types import PROJ_BY_NAME, ProjAnimType


WEAPON_PROFILES_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "definitions" / "weapon-profiles.json"
)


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


@dataclass(frozen=True)
class RangedWeaponProfile:
    shots: tuple[RangedShotProfile, ...]
    ammo_required: int = 1
    double_start_graphic: bool = False
    single_fire_sound: int | None = None



def _indexed(rows, key):
    result = {}
    for row in rows:
        value = row[key]
        if value in result:
            raise ValueError(f"Duplicate weapon profile: {key}={value}")
        result[value] = row
    return result


def _load_profiles():
    with WEAPON_PROFILES_PATH.open(encoding="utf-8") as source:
        data = json.load(source)
    if (data["revision"], data["cache"]) != (243, 2796):
        raise ValueError("Weapon profiles require revision 243/cache 2796")
    shots = {}
    for name, row in _indexed(data["shots"], "name").items():
        raw = dict(row["projectile"])
        preset = raw.pop("preset", None)
        projectile = (PROJ_BY_NAME[preset]._replace(**raw) if preset is not None
                      else ProjAnimType(**raw))
        fields = {key: value for key, value in row.items() if key not in ("name", "projectile")}
        shots[name] = RangedShotProfile(projectile, **fields)
    interfaces = _indexed(data["interfaces"], "interface")
    items = _indexed(data["items"], "id")
    interface_shots = {
        name: RangedWeaponProfile(
            tuple(shots[shot] for shot in row["shots"]), row.get("ammoRequired", 1),
            row.get("doubleStartGraphic", False), row.get("singleFireSound"),
        )
        for name, row in interfaces.items() if "shots" in row
    }
    item_shots = {item: shots[row["shot"]] for item, row in items.items() if "shot" in row}
    registered_shots = {
        name: shots[row["shot"]]
        for name, row in _indexed(data["registeredShots"], "projectileType").items()
    }
    return interfaces, items, interface_shots, item_shots, registered_shots


_INTERFACES, _ITEMS, _INTERFACE_SHOTS, _ITEM_SHOTS, _REGISTERED_SHOTS = _load_profiles()
VENATOR_BOW_ALIASES = {item: row["itemAlias"] for item, row in _ITEMS.items() if "itemAlias" in row}
ITEM_ATTACK_SPEEDS = {item: row["attackSpeed"] for item, row in _ITEMS.items() if "attackSpeed" in row}


def item_attack_animations(item_id):
    animations = _ITEMS.get(VENATOR_BOW_ALIASES.get(item_id, item_id), {}).get("attackAnimations")
    return tuple(animations) if animations is not None else None


def interface_attack_animations(interface):
    animations = _INTERFACES.get(interface, {}).get("attackAnimations")
    return tuple(animations) if animations is not None else None


def uses_melee_strength(item_id):
    """WeaponProfiles.rangedDamageSource for the Eclipse atlatl."""
    return _ITEMS.get(item_id, {}).get("usesMeleeStrength", False)


def attack_sound(item_id, interface, fight_sound):
    """Player.getAttackSound preserves an explicit silent profile."""
    profile = _ITEMS.get(VENATOR_BOW_ALIASES.get(item_id, item_id), {})
    return profile.get("attackSound", _INTERFACES.get(interface, {}).get("attackSound", fight_sound))


def ranged_launch_profile(item_id, interface):
    profile = _INTERFACES.get(interface, {})
    defence_type = profile.get("defenceType", "standard")
    sound = profile.get("launchSound", 2702)  # RangedCombatMethod defaults to Sound.SHOOT_ARROW
    profile_item = VENATOR_BOW_ALIASES.get(item_id, item_id)
    return defence_type, _ITEMS.get(profile_item, {}).get("launchSound", sound)


def bolt_effect_chance_multiplier(item_id, interface):
    """TSPS crossbow profiles opt into bolt effects; Ascension halves their chance."""
    override = _ITEMS.get(item_id, {}).get("boltEffectChanceMultiplier")
    if override is not None:
        return override
    return _INTERFACES.get(interface, {}).get("boltEffectChanceMultiplier", 0)


def attack_speed(item_id, interface, cache_speed, fallback):
    """WeaponProfiles.attackSpeed, before rapid style or spell adjustments."""
    override = ITEM_ATTACK_SPEEDS.get(VENATOR_BOW_ALIASES.get(item_id, item_id))
    if override is not None:
        return override
    if cache_speed > 0:
        return cache_speed
    return _INTERFACES.get(interface, {}).get("attackSpeed", fallback)


def melee_attack_distance(item_id, interface):
    """MeleeCombatMethod uses profile distance only, never ranged cache params."""
    return _ITEMS.get(item_id, {}).get("attackDistance", _INTERFACES.get(interface, {}).get("attackDistance", 1))


def ranged_attack_distance(item_id, interface, cache_distance):
    item_distance = _ITEMS.get(item_id, {}).get("attackDistance")
    if item_distance is not None:
        return item_distance
    if cache_distance > 0:
        return cache_distance
    return _INTERFACES.get(interface, {}).get("attackDistance", 6)


def ranged_profile(item_id, interface, projectile_type=None):
    item_profile = _ITEM_SHOTS.get(item_id)
    if item_profile is not None:
        return RangedWeaponProfile((item_profile,))
    profile = _INTERFACE_SHOTS.get(interface)
    if profile is not None:
        return profile
    registered = _REGISTERED_SHOTS.get(projectile_type)
    return RangedWeaponProfile((registered,)) if registered is not None else None
