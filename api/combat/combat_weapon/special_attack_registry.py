"""Read-only item and special attack lookup helpers."""

from api.combat.combat_weapon.special_attack_types import SpecType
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
