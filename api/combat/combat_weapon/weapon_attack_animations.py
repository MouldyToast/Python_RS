"""TSPS normal attack sequences keyed by item, interface and combat button."""

from functools import cache
import json
from pathlib import Path
from typing import NamedTuple

from api.combat.weapon_profile import (
    attack_sound, interface_attack_animations, item_attack_animations,
    ranged_launch_profile,
)


WEAPON_ATTACKS_PATH = Path(__file__).resolve().parents[3] / "data" / "definitions" / "tsps_weapon_attacks.json"

class FightStyle(NamedTuple):
    attack_type: str | None
    animation: int
    npc_animation: int
    xp_style: str | None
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
        name: (category, {int(child): FightStyle(*style) for child, style in styles.items()}, speed)
        for name, (category, styles, speed) in data["interfaces"].items()
    }
    blocks = {int(item): animation for item, animation in data["blocks"].items()}
    return items, interfaces, blocks


def weapon_interface(item_id):
    item = _weapon_attacks()[0].get(item_id)
    return item[0] if item else None


def weapon_interface_speed(interface):
    interfaces = _weapon_attacks()[1]
    return interfaces[interface or "UNARMED"][2]


def weapon_category(item_id):
    items, interfaces, _ = _weapon_attacks()
    item = items.get(item_id)
    return interfaces[item[0]][0] if item else None


def _selected_style(item_id, child):
    """WeaponInterfaceManager.assign selects the lowest child if the slot is unavailable."""
    items, interfaces, _ = _weapon_attacks()
    item = items.get(item_id)
    interface = item[0] if item else "UNARMED"
    styles = interfaces[interface][1]
    if not styles:
        # Powered staffs use their spell's cast, never a generic swing.
        return interface, child, None
    if child not in styles:
        child = min(styles)
    return interface, child, styles[child]


def weapon_fight_style(item_id, category, child):
    interface, _, style = _selected_style(item_id, child)
    if _weapon_attacks()[1][interface][0] != category or not style or style.attack_type is None:
        return None
    return style


def melee_attack_sound(item_id, child):
    interface, _, style = _selected_style(item_id, child)
    return attack_sound(item_id, interface, style.sound if style else None)


def ranged_fight_style(item_id, child):
    interface, child, style = _selected_style(item_id, child)
    if style is None or style.ranged_style is None:
        return None
    attack_type, sound = ranged_launch_profile(item_id, interface)
    return RangedFightStyle(child, style.ranged_style, attack_type, sound)


def block_animation(item_id):
    return _weapon_attacks()[2].get(item_id)


def attack_animation(item_id, child, against_npc):
    """Resolve by item profile, item override, weapon type, then fight style."""
    interface, _, style = _selected_style(item_id, child)
    if style is None:
        return None
    # The selected fight type also determines which item override applies.
    attack_type = style.attack_type
    item = _weapon_attacks()[0].get(item_id)
    target = int(against_npc)
    profile = item_attack_animations(item_id)
    if profile is not None:
        return profile[target]
    override = item[1] if item and len(item) > 1 else -1
    if isinstance(override, dict):
        override = override.get(attack_type, -1)
    if override > 0:
        return override
    profile = interface_attack_animations(interface)
    if profile is not None:
        return profile[target]
    return style.npc_animation if against_npc else style.animation
