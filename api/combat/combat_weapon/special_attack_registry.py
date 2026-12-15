"""Read-only lookup helpers for the content-owned special-attack catalog."""

from api.combat.combat_weapon.special_attack_types import AmmoProjectile, SpecType
from content.combat.data.special_attack_defs import (
    AMMO_PROJECTILES, SPEC_TYPES, WEAPON_SPECS,
)


def get_spec(obj_id: int) -> tuple[SpecType, int] | None:
    """Look up spec type and energy cost for a weapon obj ID.
    Returns (SpecType, energy_tenths) or None.
    """
    entry = WEAPON_SPECS.get(obj_id)
    if entry is None:
        return None
    spec_name, energy = entry
    spec_type = SPEC_TYPES.get(spec_name)
    if spec_type is None:
        return None
    return spec_type, energy


def get_ammo_projectile(obj_id: int) -> AmmoProjectile | None:
    """Look up projectile spotanims for an ammo item."""
    return AMMO_PROJECTILES.get(obj_id)
