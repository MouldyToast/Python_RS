"""
defend_anim_data.py - resolve the equipped item's defend animation.

TSPS block animations take precedence over the shared legacy item gameplay
catalogue (originally OpenRune items.toml and osrs-dumps).

Shields use human_shield_defence (1156) — a dedicated shield block
animation distinct from human_unarmedblock (424).  Items with explicit
overrides (e.g. Dinh's Bulwark -> 7512) keep their specific animation.
Defenders (parryingdagger) also use human_shield_defence.

OpenRune PlayerExtensions.resolveDefendAnim priority:
  1. lefthand (shield) defend_anim, if != human_unarmedblock
  2. righthand (weapon) defend_anim
  3. fallback: human_unarmedblock (424)

Items not in either source use the default (424).
"""

from api.combat.combat_weapon.weapon_attack_animations import block_animation
from api.parsers.item_gameplay_definitions import load_legacy_item_gameplay

UNARMED_BLOCK_ANIM = 424


def resolve_defend_anim(righthand_id, lefthand_id):
    """Use the off-hand block first and fall back for items absent from TSPS."""
    for item_id in (lefthand_id, righthand_id):
        if item_id is not None:
            anim = block_animation(item_id)
            if anim is None:
                anim = load_legacy_item_gameplay().block_anim(item_id)
            if anim is not None:
                return anim
    return UNARMED_BLOCK_ANIM
