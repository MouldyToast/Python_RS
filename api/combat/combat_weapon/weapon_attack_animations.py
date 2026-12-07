"""TSPS normal attack sequences keyed by item, interface and combat button."""

from functools import cache
import json
from pathlib import Path

from api.combat.combat_weapon.ascension_crossbows import ASCENSION_CROSSBOWS


WEAPON_ATTACKS_PATH = Path(__file__).resolve().parents[3] / "data" / "tsps_weapon_attacks.json"

# Overrides from TSPS WeaponProfile.ts that differ from the shared style.
_ITEM_PROFILES = {ASCENSION_CROSSBOWS: (15113, 15114), 11959: (7618, 7618), 33716: (7617, 7617)}
_TYPE_PROFILES = {
    "SHORTBOW": (426, 426),
    "LONGBOW": (426, 426),
    "CROSSBOW": (4230, 7552),
    "BLOWPIPE": (5061, 5061),
    "KNIFE": (806, 806),
    "DART": (806, 806),
    "JAVELIN": (929, 929),
    "WHIP": (1658, 1658),
    "DARK_BOW": (426, 426),
}


@cache
def _weapon_attacks():
    with WEAPON_ATTACKS_PATH.open(encoding="utf-8") as source:
        data = json.load(source)
    return {int(item): row for item, row in data["items"].items()}, data["interfaces"]


def weapon_category(item_id):
    items, interfaces = _weapon_attacks()
    item = items.get(item_id)
    return interfaces[item[0]][0] if item else None


def attack_animation(item_id, category, child, attack_type, against_npc):
    """Resolve by item profile, item override, weapon type, then fight style."""
    items, interfaces = _weapon_attacks()
    item = items.get(item_id)
    if item is None:
        return None
    interface, *overrides = item
    expected_category, styles = interfaces[interface]
    style = styles.get(str(child))
    if expected_category != category or style is None or style[0] != attack_type:
        return None
    target = int(against_npc)
    profile = _ITEM_PROFILES.get(item_id)
    if profile is not None:
        return profile[target]
    override = overrides[0] if overrides else -1
    if isinstance(override, dict):
        override = override.get(attack_type, -1)
    if override > 0:
        return override
    profile = _TYPE_PROFILES.get(interface)
    if profile is not None:
        return profile[target]
    return style[1 + target]
