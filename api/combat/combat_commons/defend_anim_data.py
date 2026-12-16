"""Equipped block sequence following TSPS Player.getBlockAnim."""

from api.combat.combat_weapon.weapon_attack_animations import block_animation

UNARMED_BLOCK_ANIM = 424


def resolve_defend_anim(righthand_id, lefthand_id):
    """Select the item first. An unlisted shield still owns the block."""
    item_id = lefthand_id if lefthand_id is not None and lefthand_id > 0 else righthand_id
    anim = block_animation(item_id)
    return UNARMED_BLOCK_ANIM if anim is None else anim
