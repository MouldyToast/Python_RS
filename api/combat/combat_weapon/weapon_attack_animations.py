"""TSPS normal attack sequences keyed by item, interface and combat button."""

from functools import cache
import json
from pathlib import Path
from typing import NamedTuple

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
# Normal ranged shot profile fields from TSPS WeaponProfile.ts.
_RANGED_PROFILES = {
    "SHORTBOW": ("standard", 2702),
    "LONGBOW": ("standard", 2700),
    "CROSSBOW": ("heavy", 2695),
    "KARILS_CROSSBOW": ("heavy", 2695),
    "BALLISTA": ("heavy", 2695),
    "BLOWPIPE": ("light", 2696),
    "KNIFE": ("light", 2696),
    "DART": ("light", 2696),
    "JAVELIN": ("heavy", 2696),
    "OBBY_RINGS": ("standard", 2696),
    "THROWNAXE": ("light", 2702),  # RangedCombatMethod's default launch sound
    "CHINCHOMPA": ("heavy", 2696),
}
_ITEM_LAUNCH_SOUNDS = {
    27610: 6797, 27612: 6797,  # Venator bow
}

# WeaponProfile.ts interface reach. The item overrides also include the
# loaded EclipseAtlatl and Weapons.Gauntlet profiles.
_RANGED_INTERFACE_DISTANCES = {
    "SHORTBOW": 7, "LONGBOW": 10, "CROSSBOW": 7, "KARILS_CROSSBOW": 8,
    "BLOWPIPE": 5, "KNIFE": 4, "DART": 3, "JAVELIN": 5, "OBBY_RINGS": 7,
    "THROWNAXE": 4, "BALLISTA": 9, "DARK_BOW": 10,
}
_RANGED_ITEM_DISTANCES = {
    ASCENSION_CROSSBOWS: 6,
    29000: 6, 29851: 6,  # Eclipse atlatl
    # CrystalBow.ts uses 10 for the static and degrading bows.
    **dict.fromkeys((*range(4214, 4224), *range(11748, 11759),
                     4212, 23983, 23985, 24123), 10),
    # Regular and corrupted Gauntlet bows.
    **dict.fromkeys((23855, 23856, 23857, 23901, 23902, 23903), 10),
}


def ranged_attack_distance(item_id, cache_distance):
    item_distance = _RANGED_ITEM_DISTANCES.get(item_id)
    if item_distance is not None:
        return item_distance
    if cache_distance > 0:
        return cache_distance
    item = _weapon_attacks()[0].get(item_id)
    return _RANGED_INTERFACE_DISTANCES.get(item[0], 6) if item else 6


class FightStyle(NamedTuple):
    attack_type: str
    animation: int
    npc_animation: int
    xp_style: str
    sound: int | None
    ranged_style: str | None = None


class RangedFightStyle(NamedTuple):
    child: int
    name: str
    attack_type: str
    launch_sound: int


@cache
def _weapon_attacks():
    with WEAPON_ATTACKS_PATH.open(encoding="utf-8") as source:
        data = json.load(source)
    items = {int(item): row for item, row in data["items"].items()}
    interfaces = {
        name: (category, {int(child): FightStyle(*style) for child, style in styles.items()})
        for name, (category, styles) in data["interfaces"].items()
    }
    blocks = {int(item): animation for item, animation in data["blocks"].items()}
    return items, interfaces, blocks


def weapon_category(item_id):
    items, interfaces, _ = _weapon_attacks()
    item = items.get(item_id)
    return interfaces[item[0]][0] if item else None


def weapon_fight_style(item_id, category, child):
    items, interfaces, _ = _weapon_attacks()
    item = items.get(item_id)
    if item is None:
        return None
    expected_category, styles = interfaces[item[0]]
    if expected_category == category:
        return styles.get(child)
    return None


def ranged_fight_style(item_id, category, child, fallback_sound):
    style = weapon_fight_style(item_id, category, child)
    if style is None:
        child = 0
        style = weapon_fight_style(item_id, category, child)
    if style is None or style.ranged_style is None:
        return None
    interface = _weapon_attacks()[0][item_id][0]
    attack_type, sound = _RANGED_PROFILES.get(interface, ("standard", fallback_sound))
    return RangedFightStyle(child, style.ranged_style, attack_type,
                            _ITEM_LAUNCH_SOUNDS.get(item_id, sound))


def block_animation(item_id):
    return _weapon_attacks()[2].get(item_id)


def attack_animation(item_id, category, child, attack_type, against_npc):
    """Resolve by item profile, item override, weapon type, then fight style."""
    style = weapon_fight_style(item_id, category, child)
    if style is None or style.attack_type != attack_type:
        return None
    interface, *overrides = _weapon_attacks()[0][item_id]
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
    return style.npc_animation if against_npc else style.animation
