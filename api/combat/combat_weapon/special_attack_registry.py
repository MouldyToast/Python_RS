"""Read-only item and special attack lookup helpers."""

from functools import cache

from api.combat.combat_weapon.special_attack_types import AmmoProjectile, SpecType
from api.parsers.item_gameplay_definitions import load_legacy_item_gameplay
from api.parsers.special_attack_definitions import load_special_attack_definitions


def get_spec(obj_id: int) -> tuple[SpecType, int] | None:
    """Look up spec type and energy cost for a weapon obj ID."""
    definitions = load_special_attack_definitions()
    entry = definitions.weapons.get(obj_id)
    if entry is None:
        return None
    spec_name, energy = entry
    return definitions.profiles[spec_name], energy


def get_spec_type(name: str) -> SpecType:
    """Return the registered profile shared by all variants of a special."""
    return load_special_attack_definitions().profiles[name]


def get_spec_item_ids(name: str) -> tuple[int, ...]:
    return tuple(item_id for item_id, (spec_name, _) in load_special_attack_definitions().weapons.items()
                 if spec_name == name)


def get_special_animation_overrides(obj_id: int):
    return load_special_attack_definitions().animation_overrides.get(obj_id)


@cache
def _ammo_projectiles():
    """Compatibility view of the shared legacy ammunition definitions."""
    return {
        item_id: AmmoProjectile(
            *(None if value == -1 else value for value in item.ammo_fx),
            double_id=item.ammo_double_launch_graphic,
        )
        for item_id, item in load_legacy_item_gameplay().by_id.items()
        if item.ammo_fx is not None
    }


def get_ammo_projectile(obj_id: int) -> AmmoProjectile | None:
    """Look up legacy projectile FX for an ammo item."""
    return _ammo_projectiles().get(obj_id)
