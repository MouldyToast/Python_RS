"""Shared special attack resolution for combat and the combat tab."""

from functools import cache
from typing import NamedTuple

from api.combat.combat_weapon.special_attack_types import CombatSpecial, SpecType
from api.parsers.special_attack_definitions import load_special_attack_definitions


class ResolvedSpecial(NamedTuple):
    profile: SpecType
    energy: int
    method: CombatSpecial | None


def _index_specials(definitions, methods):
    by_item = {
        item: ResolvedSpecial(definitions.profiles[name], energy, None)
        for item, (name, energy) in definitions.weapons.items()
    }
    by_name = dict(definitions.profiles)
    seen = set()
    for method in methods:
        if method.id in seen or method.profile.name in by_name:
            raise ValueError(f"Duplicate special registration {method.id}")
        seen.add(method.id)
        by_name[method.profile.name] = method.profile
        overrides = dict(method.energy_overrides)
        for item in method.item_ids:
            if item in by_item:
                raise ValueError(f"Duplicate special for item {item}")
            energy = overrides.get(item, method.energy_tenths)
            by_item[item] = ResolvedSpecial(method.profile, energy, method)
    return by_item, by_name


@cache
def _registry():
    # Defer loading content until combat helpers have finished importing.
    from content.combat.special_attacks import REGISTERED_SPECIALS
    return _index_specials(load_special_attack_definitions(), REGISTERED_SPECIALS)


def get_for_weapon_id(obj_id: int) -> ResolvedSpecial | None:
    return _registry()[0].get(obj_id)


def get_spec(obj_id: int) -> tuple[SpecType, int] | None:
    entry = get_for_weapon_id(obj_id)
    return (entry.profile, entry.energy) if entry else None


def get_spec_type(name: str) -> SpecType:
    return _registry()[1][name]


def get_spec_item_ids(name: str) -> tuple[int, ...]:
    return tuple(item for item, entry in _registry()[0].items() if entry.profile.name == name)


def get_special_animation_overrides(obj_id: int):
    return load_special_attack_definitions().animation_overrides.get(obj_id)
