"""
ranged_ammo.py — ranged ammo validation + consumption (rsmod
api/combat/combat-manager: RangedAmmoManager.kt, with the
compatibility rules from combat-commons RangedAmmunition).

Extracted from combat_pvn.py (combat decomposition, Extraction 5):
check_ammo + consume_ammo (underscore dropped — public API), plus the
category constants and _obj_category helper only they use.

Callers: combat_pvn.swing_ranged (the normal swing) and
api/combat/combat_manager/special_attack_manager (the ranged spec paths run the same
attemptAmmoUsage gate as a normal swing).
"""

__all__ = [
    "check_ammo",
    "consume_ammo",
]

import random

from api.combat.combat_commons import AMMO_BREAK_SIDES
from api.combat.combat_weapon.ascension_crossbows import ASCENSION_BOLT_PROJECTILES, ASCENSION_CROSSBOWS
from api.combat.combat_weapon.combat_equipment import INV_WORN, WEARPOS_RIGHTHAND
from api.combat.ranged.ammo_recovery import avas_recovery
from api.combat.ranged.blowpipe import PIPES, readiness_message
from api.combat.ranged.crystal_bow import BOW_OF_FAERDHINEN
from api.combat.ranged.ranged_data import (
    EMPTY_CRYSTAL_BOW_COPIES, RANGED_WEAPONS, ammunition_base_id,
)
from api.player_output.output import _msg
from content.items.bow_of_faerdhinen import BOW
from engine.game.ground_obj import get_ground_objs
from engine.game.item import item_meta, item_stack

# ── Ammo compatibility ─────────────────────────────────────────────
# rsmod RangedAmmunition.attemptAmmoUsage. Category/param ids from
# rsmod/.data/symbols (osrs-dumps leaves category.sym and param.sym
# unnamed). Without this a bow fires bolts, a ballista fires arrows,
# and the dark bow spec picks its smoke variant because bolts are not
# in DRAGON_ARROW_IDS.
CAT_CROSSBOW = 37
CAT_ARROWS = 62
CAT_CROSSBOW_BOLT = 63
CAT_BOW = 64
CAT_BALLISTA = 567
CAT_JAVELIN = 601
CAT_DRAGON_ARROW = 701

PARAM_LEVELREQUIRE = 23


def _obj_category(equipment, obj_id):
    """Numeric category for an obj, or -1.

    entity_defs.category returns raw['category'] straight out of
    dump.obj, i.e. the symbol string "category_64" — not an int. Parse
    the suffix. Tolerates an int (in case the decoder path is used
    instead) and a missing value.
    """
    d = equipment.defs.objs.get(obj_id)
    if d is None:
        return -1
    c = getattr(d, "category", None)
    if isinstance(c, int):
        return c
    if isinstance(c, str) and c.startswith("category_"):
        try:
            return int(c[len("category_"):])
        except ValueError:
            return -1
    return -1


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
    if weapon_id == BOW_OF_FAERDHINEN and not BOW.charges_of(ammo):
        return False
    wcat = _obj_category(equipment, weapon_id)
    ranged_weapon = RANGED_WEAPONS.get(weapon_id)
    if ranged_weapon is not None and (ranged_weapon.projectile_type == "thrown"
                                      or ranged_weapon.uses_weapon_slot_ammo(weapon_id)):
        if ammo is not None and ammo[0] == weapon_id and ammo[1] > 0:
            return True
        _msg(session, "You don't have the required amount of ammunition to fire that.")
        return False
    if ranged_weapon is None and wcat not in (CAT_CROSSBOW, CAT_BOW, CAT_BALLISTA):
        return True             # thrown / blowpipe / chargebow — no gate

    if ammo is None or ammo[1] <= 0:
        _msg(session, "There are no javelins in your quiver."
             if wcat == CAT_BALLISTA
             else "There is no ammo left in your quiver.")
        return False

    ammo_id = ammo[0]
    if ranged_weapon is not None:
        base_id = ammo_id if ranged_weapon.projectile_type == "blowpipe" else ammunition_base_id(ammo_id)
        if base_id in ranged_weapon.ammunition_ids:
            return True
        definition = equipment.defs.objs.get(weapon_id)
        name = definition.name.lower() if definition and definition.name else ""
        weapon = "crossbow" if "crossbow" in name or "ballista" in name else "bow"
        _msg(session, f"You can't use that ammo with your {weapon}.")
        return False

    acat = _obj_category(equipment, ammo_id)

    if wcat == CAT_BALLISTA:
        # rsmod validateJavelins: category only, no level check.
        if acat != CAT_JAVELIN:
            _msg(session, "You can't use that ammo with your ballista.")
            return False
        return True

    if wcat == CAT_CROSSBOW:
        if weapon_id == ASCENSION_CROSSBOWS:
            if ammo_id not in ASCENSION_BOLT_PROJECTILES:
                _msg(session, "Your Ascension crossbows can only fire Ascension bolts.")
                return False
            return True
        if acat != CAT_CROSSBOW_BOLT:
            _msg(session, "You can't use that ammo with your crossbow.")
            return False
        weapon_word, ammo_word = "crossbow", "bolts"
    else:
        # Dragon arrows sit in their own category, but any bow taking
        # regular arrows accepts them subject to levelrequire — which is
        # what stops a magic shortbow firing them.
        if acat not in (CAT_ARROWS, CAT_DRAGON_ARROW):
            _msg(session, "You can't use that ammo with your bow.")
            return False
        weapon_word, ammo_word = "bow", "arrows"

    if (equipment.param(ammo_id, PARAM_LEVELREQUIRE, 0)
            > equipment.param(weapon_id, PARAM_LEVELREQUIRE, 0)):
        _msg(session, f"Your {weapon_word} isn't powerful enough for "
                      f"those {ammo_word}.")
        return False
    return True


def consume_ammo(session, npc, wearpos, *, equip_ctx=None):
    """rsmod RangedAmmunition.detractAmmo + useAmmo drop roll: one
    ammo off the worn stack (slot cleared at 0, no appearance
    rebuild needed for the quiver), then randomBoolean(5) drops it
    at the target's tile (immediately, not at arrival —
    documented timing simplification; no conserve sources exist)."""
    from api.player_output.output import _send_inv
    item = session.worn[wearpos]
    obj_id, count = item[0], item[1]
    session.worn[wearpos] = (obj_id, count - 1) if count > 1 else None
    if count == 1 and wearpos == WEARPOS_RIGHTHAND and equip_ctx is not None:
        from api.inv_plugin.combat_equipment_ops import after_equipment_change
        _msg(session, "You have run out of ammunition!")
        after_equipment_change(equip_ctx, session)
    else:
        _send_inv(session, INV_WORN, session.worn)
    if random.randint(0, AMMO_BREAK_SIDES - 1) == 0:
        get_ground_objs().spawn_and_send(session, obj_id, 1,
                                         npc.cur_x, npc.cur_z)


def spend_quiver_shot(session, npc, wearpos, landing_tick=None, *, amount=1):
    """CombatFactory.decrementAmmo for registered quiver-fed shots."""
    from api.player_output.output import _send_inv

    recovery = avas_recovery(session.worn[1], session.worn[4])
    item = session.worn[wearpos]
    obj_id, count = item[:2]
    paid = dropped = 0
    for _ in range(min(amount, count)):
        roll = random.randrange(100)
        if roll < 100 - recovery:
            paid += 1
            dropped += roll >= 20
    if not paid:
        return

    meta = item_meta(item)
    remaining = count - paid
    session.worn[wearpos] = item_stack(obj_id, remaining, meta) if remaining else None
    _send_inv(session, INV_WORN, session.worn)
    if dropped:
        ground = get_ground_objs()
        if landing_tick is None:
            ground.spawn_and_send(session, obj_id, dropped, npc.cur_x, npc.cur_z,
                                  level=npc.level, receiver=session.username, meta=meta)
        else:
            ground.schedule_drop(landing_tick, session.username, obj_id, npc.cur_x, npc.cur_z,
                                 npc.level, meta, count=dropped)
