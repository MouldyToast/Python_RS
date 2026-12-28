"""Registered shot validation and ammunition payment for normal and special attacks."""

import random

from api.combat.combat_weapon.combat_equipment import INV_WORN, WEARPOS_QUIVER, WEARPOS_RIGHTHAND
from api.combat.ranged.ammo_recovery import avas_recovery
from api.combat.ranged.blowpipe import PIPES, readiness_message
from api.combat.ranged.crystal_bow import spend_crystal_shot
from api.combat.ranged.ranged_data import (
    CHINCHOMPAS, CRYSTAL_BOWS, EMPTY_CRYSTAL_BOW_COPIES, RANGED_WEAPONS, ammunition_base_id,
)
from api.player_output.output import _msg
from api.combat.combat_weapon.special_attack_registry import registry_for
from engine.game.ground_obj import get_ground_objs
from engine.game.item import item_meta, item_stack

ETHER_BOWS = {22550: "revenant-weapon:charges", 27655: "webweaver-bow:charges"}


def shot_ammo(weapon_id, worn):
    """Return the paying slot, worn stack and TSPS ammunition ID for the flight."""
    weapon = RANGED_WEAPONS.get(weapon_id)
    if weapon is not None and weapon.uses_weapon_slot_ammo:
        return WEARPOS_RIGHTHAND, worn[WEARPOS_RIGHTHAND], weapon.self_ammo_id
    if weapon_id in PIPES:
        return WEARPOS_RIGHTHAND, worn[WEARPOS_RIGHTHAND], None
    stack = worn[WEARPOS_QUIVER]
    return WEARPOS_QUIVER, stack, stack[0] if stack else None


def check_ammo(equipment, session, weapon_id, ammo):
    """True if `weapon_id` accepts `ammo`, messaging the player if not.

    Validation and messaging only — no ammo is consumed. `ammo` is the
    worn tuple (obj_id, count) or None.
    """
    if weapon_id in EMPTY_CRYSTAL_BOW_COPIES:
        _msg(session, "Your crystal bow has no charges left.")
        return False
    if weapon_id in PIPES:
        message = readiness_message(session.worn[WEARPOS_RIGHTHAND])
        if message is not None:
            _msg(session, message)
            return False
        return True
    charges = registry_for(equipment).effects(weapon_id).charges
    if charges and not charges(ammo):
        return False
    if weapon_id in ETHER_BOWS:
        key = ETHER_BOWS[weapon_id]
        if not ammo or (item_meta(ammo) or {}).get(key, 0) <= 0:
            _msg(session, "There is not enough revenant ether left powering your bow.")
            return False
    weapon = RANGED_WEAPONS.get(weapon_id)
    if weapon is None:
        return False
    if weapon.uses_weapon_slot_ammo:
        if ammo and ammo[0] == weapon_id and ammo[1] > 0:
            return True
        _msg(session, "You don't have the required amount of ammunition to fire that.")
        return False
    if not ammo or ammo[1] <= 0:
        _msg(session, "You'll need to equip some suitable arrows to use the bow you're holding."
             if weapon.ammunition_ids.intersection((882, 892)) else "There is no ammo left in your quiver.")
        return False
    # Quiver blowpipes require a plain dart, even when its poisoned copy can be thrown.
    base = ammo[0] if weapon.projectile_type == "blowpipe" else ammunition_base_id(ammo[0])
    if base in weapon.ammunition_ids:
        return True
    name = equipment.name(weapon_id).lower()
    kind = "crossbow" if "crossbow" in name or "ballista" in name else "bow"
    _msg(session, f"You can't use that ammo with your {kind}.")
    return False


def spend_weapon_charge(session, slot, item, equip_ctx):
    from api.player_output.output import _send_inv

    if item[0] in CRYSTAL_BOWS:
        updated = spend_crystal_shot(item)
        if updated is item:
            return
    else:
        key = ETHER_BOWS[item[0]]
        meta = dict(item_meta(item))
        charges = meta.pop(key) - 1
        if charges:
            meta[key] = charges
        updated = item_stack(item[0], item[1], meta)
    session.worn[slot] = updated
    if updated[0] != item[0] and equip_ctx is not None:
        from api.inv_plugin.combat_equipment_ops import after_equipment_change
        after_equipment_change(equip_ctx, session, preserve_special=True)
    else:
        _send_inv(session, INV_WORN, session.worn)
    if updated[0] in EMPTY_CRYSTAL_BOW_COPIES:
        _msg(session, "Your crystal bow has run out of charges.")


def spend_quiver_shot(session, npc, wearpos, landing_tick=None, *, amount=1, equip_ctx=None):
    """Pay the fired stack after rolls. Only recovered ground items wait for landing."""
    from api.player_output.output import _send_inv

    recovery = avas_recovery(session.worn[1], session.worn[4])
    item = session.worn[wearpos]
    obj_id, count = item[:2]
    paid = dropped = 0
    for _ in range(min(amount, count)):
        roll = 0 if obj_id in CHINCHOMPAS else random.randrange(100)
        if roll < 100 - recovery:
            paid += 1
            dropped += roll >= 20
    if not paid:
        return

    meta = item_meta(item)
    remaining = count - paid
    session.worn[wearpos] = item_stack(obj_id, remaining, meta) if remaining else None
    last_throw = wearpos == WEARPOS_RIGHTHAND and not remaining
    if last_throw:
        _msg(session, "You have run out of ammunition!")
    if last_throw and equip_ctx is not None:
        from api.inv_plugin.combat_equipment_ops import after_equipment_change
        after_equipment_change(equip_ctx, session)
    else:
        _send_inv(session, INV_WORN, session.worn)
    if dropped:
        ground = get_ground_objs()
        area = getattr(npc, "private_area", None)
        if landing_tick is None:
            ground.add(obj_id, dropped, npc.cur_x, npc.cur_z,
                       level=npc.level, receiver=session.username, meta=meta, fired=True,
                       area=area, tick=area.loc_world._current_tick if area else 0)
        else:
            ground.schedule_drop(landing_tick, session.username, obj_id, npc.cur_x, npc.cur_z,
                                 npc.level, meta, count=dropped, area=area)
