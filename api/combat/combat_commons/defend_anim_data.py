"""Equipped block sequence following TSPS Player.getBlockAnim."""

from api.combat.combat_weapon.weapon_attack_animations import block_animation

UNARMED_BLOCK_ANIM = 424


def resolve_defend_anim(righthand_id, lefthand_id):
    """Select the item first. An unlisted shield still owns the block."""
    item_id = lefthand_id if lefthand_id is not None and lefthand_id > 0 else righthand_id
    anim = block_animation(item_id)
    return UNARMED_BLOCK_ANIM if anim is None else anim


def player_block_anim(session):
    from api.combat.combat_weapon.combat_equipment import WEARPOS_LEFTHAND, WEARPOS_RIGHTHAND

    weapon = session.worn[WEARPOS_RIGHTHAND]
    shield = session.worn[WEARPOS_LEFTHAND]
    return resolve_defend_anim(weapon[0] if weapon else None, shield[0] if shield else None)
