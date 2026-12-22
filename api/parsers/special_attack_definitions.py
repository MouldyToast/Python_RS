"""Shared loader for existing Python_RS special attack data.

The legacy catalogue supplies static profiles, item registrations and visual
overrides. Executable special attack mechanics remain in content handlers.
"""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from config import require_cache_snapshot

from api.combat.combat_weapon.special_attack_types import SpecType


SPECIAL_ATTACKS_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "definitions" / "special-attacks-legacy.json"
)


@dataclass(frozen=True)
class SpecialAttackDefinitions:
    profiles: Mapping[str, SpecType]
    weapons: Mapping[int, tuple[str, int]]
    animation_overrides: Mapping[int, Mapping[str, int]]
    sweep_colours: Mapping[int, str]
    sweep_arcs: Mapping[str, Mapping[str, int]]


@cache
def load_special_attack_definitions() -> SpecialAttackDefinitions:
    with SPECIAL_ATTACKS_PATH.open(encoding="utf-8") as source:
        data = json.load(source)
    require_cache_snapshot(data, "Special attack definitions")

    profiles = {}
    for row in data["profiles"]:
        name = row["name"]
        if name in profiles:
            raise ValueError(f"Duplicate special attack profile: {name}")
        profiles[name] = SpecType(**{**row, "effects": tuple(row.get("effects", ()))})
    weapons = {}
    overrides = {}
    colours = {}
    arcs = {colour: MappingProxyType(directions) for colour, directions in data["sweepArcs"].items()}
    for row in data["weapons"]:
        item_id = row["id"]
        name = row["special"]
        energy = row["energyTenths"]
        if item_id in weapons or name not in profiles or type(energy) is not int or not 0 <= energy <= 1000:
            raise ValueError(f"Invalid special attack registration: {row}")
        weapons[item_id] = (name, energy)
        if "animationOverrides" in row:
            overrides[item_id] = MappingProxyType(row["animationOverrides"])
        if "sweepColour" in row:
            colour = row["sweepColour"]
            if colour not in arcs:
                raise ValueError(f"Unknown sweep colour: {colour}")
            colours[item_id] = colour
    return SpecialAttackDefinitions(
        MappingProxyType(profiles), MappingProxyType(weapons), MappingProxyType(overrides),
        MappingProxyType(colours), MappingProxyType(arcs),
    )
