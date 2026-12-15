"""Load shared revision-243 equipment predicate groups.

The catalogue supplies item membership, not combat effects. The worn equipment
checks and their callers continue to decide when the effects apply.
"""

import json
from functools import cache
from pathlib import Path
from types import MappingProxyType
from typing import Mapping

from api.combat.ranged.ranged_data import BOW_OF_FAERDHINEN_ARROWS


EQUIPMENT_GROUPS_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "definitions" / "equipment-groups.json"
)


def _parse_equipment_groups(data) -> Mapping[str, frozenset[int]]:
    if (data["revision"], data["cache"]) != (243, 2796):
        raise ValueError("Equipment groups require revision 243/cache 2796")

    groups = {}
    for row in data["groups"]:
        name = row["name"]
        if not name or name in groups:
            raise ValueError(f"Invalid or duplicate equipment group: {name}")
        items = set()
        for item in row["items"]:
            item_id = item["id"]
            if type(item_id) is not int or item_id < 0 or item_id in items or not item["symbol"]:
                raise ValueError(f"Invalid or duplicate equipment item in {name}: {item}")
            items.add(item_id)
        if "includeRangedRegistration" in row:
            registration = row["includeRangedRegistration"]
            if registration != "crystal":
                raise ValueError(f"Unknown ranged registration in {name}: {registration}")
            items.update(BOW_OF_FAERDHINEN_ARROWS)
        if not items:
            raise ValueError(f"Empty equipment group: {name}")
        groups[name] = frozenset(items)
    return MappingProxyType(groups)


@cache
def load_equipment_groups() -> Mapping[str, frozenset[int]]:
    with EQUIPMENT_GROUPS_PATH.open(encoding="utf-8") as source:
        return _parse_equipment_groups(json.load(source))


# Only the charged item activates the Shadow passive. Keep its item handler
# and the worn predicate pointed to the same definition.
TUMEKENS_SHADOW, = load_equipment_groups()["tumekens_shadow"]
