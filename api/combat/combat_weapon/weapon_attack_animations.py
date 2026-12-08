"""TSPS normal attack sequences keyed by item, interface and combat button."""

from functools import cache
import json
from pathlib import Path
from typing import NamedTuple

from api.combat.combat_weapon.ascension_crossbows import ASCENSION_CROSSBOWS
from api.combat.weapon_profile import VENATOR_BOW_ALIASES
from content.items import kings_barrage
from content.items.eclipse_atlatl import ATLATL_DARTS
from content.items.tonalztics_of_ralos import CHARGED as RALOS_CHARGED, UNCHARGED as RALOS_UNCHARGED


WEAPON_ATTACKS_PATH = Path(__file__).resolve().parents[3] / "data" / "tsps_weapon_attacks.json"

# Overrides from TSPS WeaponProfile.ts that differ from the shared style.
_ITEM_PROFILES = {
    ASCENSION_CROSSBOWS: (15113, 15114), 11959: (7618, 7618),
    33716: (7617, 7617), 30374: (11938, 11938),
    **dict.fromkeys(ATLATL_DARTS, (11057, 11057)),
    RALOS_UNCHARGED: (10922, 10922), RALOS_CHARGED: (10923, 10923),
    kings_barrage.KINGS_BARRAGE: kings_barrage.ATTACK_ANIMATIONS,
}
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
    **dict.fromkeys(ATLATL_DARTS, 2696),
}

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


def weapon_interface(item_id):
    item = _weapon_attacks()[0].get(item_id)
    return item[0] if item else None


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
    profile_item = VENATOR_BOW_ALIASES.get(item_id, item_id)
    return RangedFightStyle(child, style.ranged_style, attack_type,
                            _ITEM_LAUNCH_SOUNDS.get(profile_item, sound))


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
