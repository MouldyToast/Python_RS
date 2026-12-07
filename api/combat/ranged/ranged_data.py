"""Weapon and ammunition registrations from TSPS ranged/RangedData.ts."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Ammunition:
    projectile_id: int
    launch_graphic: int | None = None


@dataclass(frozen=True)
class RangedWeapon:
    ammunition_ids: frozenset[int]


AMMUNITION = {
    28872: Ammunition(27),  # Sunlight antler bolts
    28878: Ammunition(27),  # Moonlight antler bolts
}

RANGED_WEAPONS = {
    28869: RangedWeapon(frozenset({28872, 28878})),  # Hunters' sunlight crossbow
}
