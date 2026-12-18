import logging

from api.bank import bank_item_forms
from api.combat.combat_weapon.combat_equipment import PARAM_WEAR_OP_INDEX
from api.config import refs
from engine.game.inv import _get_inv, inv_send

from .bank_looting_bag import OBJ_LOOTING_BAG, open_view

logger = logging.getLogger("rsprox.content.bank")

VARP_IF1_SPECIAL = refs.varps.if1
VARP_IF2_WEAR = refs.varps.if2
VARP_IF3_CONSUMABLE = refs.varps.if3
VARP_IF4_FILL = refs.varps.if4

_ESSENCE_POUCH_BITS = (
    (5509,  603),
    (5510,  604),
    (5512,  605),
    (5514,  606),
    (26784, 13682),
)

_ESSENCE_POUCH_DEGRADE = {5511: 5510, 5513: 5512,
                          5515: 5514, 26786: 26784}

_ESSENCE_POUCH_OBJS = (frozenset(o for o, _ in _ESSENCE_POUCH_BITS)
                       | frozenset(_ESSENCE_POUCH_DEGRADE))

PARAM_STATIC_EXTRAOP = "param_595"

_CONSUME_OPS = frozenset(("eat", "drink", "heal", "consume",
                          "chew", "chomp"))


def _has_wear_op(server, obj_id):
    defn = bank_item_forms.objdef(server, obj_id)
    if defn is None or not defn.raw.get("wearpos"):
        return False
    idx = defn.param_int(PARAM_WEAR_OP_INDEX, 2)
    if idx < 1:
        return False
    return bool(defn.raw.get(f"iop{idx}"))


def _is_consumable(server, obj_id):
    defn = bank_item_forms.objdef(server, obj_id)
    if defn is None:
        return False
    return (defn.raw.get("iop1", "").strip().lower() in _CONSUME_OPS)


def _has_static_extra_op(server, obj_id):
    defn = bank_item_forms.objdef(server, obj_id)
    if defn is None:
        return False
    return bool(defn.params.get(PARAM_STATIC_EXTRAOP, "").strip())


def refresh_side_ops(session, server):
    backpack = _get_inv(session)
    wear_bits = 0
    consume_bits = 0
    for slot in range(backpack.size):
        entry = backpack[slot]
        if entry is None:
            continue
        obj_id = entry[0]
        if _has_static_extra_op(server, obj_id):
            continue
        if _has_wear_op(server, obj_id):
            wear_bits |= 1 << slot
        elif obj_id == OBJ_LOOTING_BAG or _is_consumable(server,
                                                         obj_id):
            consume_bits |= 1 << slot

    special_bits = 0
    for bit, (_obj, count_varbit) in enumerate(_ESSENCE_POUCH_BITS):
        if session.varps.get_varbit(count_varbit) > 0:
            special_bits |= 1 << bit

    session.varps.set_varp(VARP_IF2_WEAR, wear_bits)
    session.varps.set_varp(VARP_IF3_CONSUMABLE, consume_bits)
    session.varps.set_varp(VARP_IF1_SPECIAL, special_bits)
    session.varps.set_varp(VARP_IF4_FILL, 0)


def resync_backpack(session, backpack, op, slot):
    if op == 9 or (op != 10 and 0 <= slot < backpack.size):
        inv_send(session, backpack)


def on_side_extra_op(session, server, equip_ctx, slot):
    obj_id = _get_inv(session)[slot][0]

    if _has_wear_op(server, obj_id):
        if equip_ctx is None:
            logger.warning(f"[{session.username}] bank extra op: no "
                           f"EquipCtx — cannot equip")
            return
        from api.inv_plugin.combat_equipment_ops import equip_from_inv
        equip_from_inv(equip_ctx, session, slot)
        refresh_side_ops(session, server)
        return

    if obj_id == OBJ_LOOTING_BAG:
        open_view(session, server, obj_id)
        return

    if obj_id in _ESSENCE_POUCH_OBJS:
        base = _ESSENCE_POUCH_DEGRADE.get(obj_id, obj_id)
        logger.info(f"[{session.username}] bank extra op: essence "
                    f"pouch obj {obj_id} (base {base}) slot {slot} — "
                    f"no pouch system, op shown for parity only")
        return

    if _is_consumable(server, obj_id):
        logger.info(f"[{session.username}] bank extra op: consume "
                    f"obj {obj_id} slot {slot} — no eating system, "
                    f"op shown for parity only")
        return
