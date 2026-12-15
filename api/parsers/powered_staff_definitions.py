"""Static charge and cast profiles for the existing powered-staff handlers."""

import json
from functools import cache
from pathlib import Path
from types import MappingProxyType

from engine.game.proj_types import PROJ_BY_NAME, ProjAnimType


POWERED_STAVES_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "definitions" / "powered-staves.json"
)


def item_id(row):
    value = row["id"]
    if type(value) is not int or value < 0 or not row["symbol"]:
        raise ValueError(f"Invalid powered-staff item reference: {row}")
    return value


def item_pairs(rows):
    # Full tridents deliberately share an empty ID with refillable tridents.
    pairs = tuple((item_id(row["charged"]), item_id(row["uncharged"])) for row in rows)
    if not pairs or len({charged for charged, _ in pairs}) != len(pairs):
        raise ValueError("Invalid or duplicate powered-staff charged variants")
    return pairs


def resource_costs(rows):
    costs = tuple((item_id(row), row["quantity"]) for row in rows)
    if (not costs or len({obj for obj, _ in costs}) != len(costs)
            or any(type(count) is not int or count < 1 for _, count in costs)):
        raise ValueError("Invalid or duplicate powered-staff resource costs")
    return costs


def _cast_profile(raw):
    fields = dict(raw)
    if "projectile" in fields:
        projectile = dict(fields["projectile"])
        preset = projectile.pop("preset", None)
        if preset is None:
            fields["projectile"] = ProjAnimType(**projectile)
        else:
            base = PROJ_BY_NAME[preset]
            fields["projectile"] = base._replace(**projectile) if projectile else base
    return MappingProxyType(fields)


@cache
def load_powered_staff_definitions():
    with POWERED_STAVES_PATH.open(encoding="utf-8") as source:
        data = json.load(source)
    if (data["revision"], data["cache"]) != (243, 2796):
        raise ValueError("Powered staves require revision 243/cache 2796")
    return data


def staff_definition(family):
    return load_powered_staff_definitions()["families"][family]


@cache
def cast_profile(family=None, variant=None):
    """Read a cast profile at its original default, family or spell scope.

    Keep explicit overrides (including null and false) separate from inherited
    values. Callers still select a staff and apply its original precedence.
    """
    data = load_powered_staff_definitions()
    if family is None:
        return _cast_profile(data["castDefaults"])
    definition = data["families"][family]
    if variant is not None:
        return _cast_profile(definition["spellVariants"][variant])
    return _cast_profile(definition["cast"])
