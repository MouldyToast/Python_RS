"""Shared bankside/deposit-box extra-operation masks and dispatch.

Reference TSPS main 189997cfebbc4fb77bbbb58ede30253942d258b1: Bank.ts
sideWearOpsMask/sideConsumeOpsMask -> sendSideOps, handleBankWidget ->
consumeFromSide/equipFromSide; LootingBag.plugin.js viewInBank.
Revision 243: bankside_extraop (2576), if1..if4 and params 148/595.
Retain Python_RS's existing wear precedence, pouch count bits and inert
consumable/pouch actions; real mutations stay in the equipment API.
"""

import logging

from api.bank import bank_item_forms
from api.config import refs
from engine.game.inv import _get_inv, inv_send

from .bank_looting_bag import OBJ_LOOTING_BAG, open_view

logger = logging.getLogger("rsprox.content.bank")

# ── bankside extra ops ────────────────────────────────────────────
# [proc,bankside_extraop] reads four generic scratch varps.  We drive
# wear, consumable and essence-pouch masks; if4 is written as 0 so a
# stale value left by another interface can't surface a phantom op.
# [proc,bankside_extraop].  if1 is keyed by OBJ TYPE, in a switch_obj;
# if2/if3/if4 are keyed by SLOT, via testbit(%ifN, $int).  That is why
# only if1 needs the containers themselves to exist:
#   if1 bit 0-4  rcu_pouch_small..colossal  -> "Empty"   (10B)
#   if1 bit 5    coal_bag                   -> "Fill"    (10C)
# The looting bag is NOT in that switch — it falls to the default
# branch and takes its op from if3, because obj 11941 has iop1=Open
# and no param_148, so oc_iop($obj, 1) resolves to "Open".
VARP_IF1_SPECIAL = refs.varps.if1      # rune pouch / coal bag — lands with 10B/10C
VARP_IF2_WEAR = refs.varps.if2         # per-slot: oc_iop(obj, param_148)
VARP_IF3_CONSUMABLE = refs.varps.if3   # per-slot: oc_iop(obj, 1) — eat/drink,
                            # and "Open" on a container like 11941
VARP_IF4_FILL = refs.varps.if4         # per-slot: "Fill" — no rsmod equivalent

# ── essence pouches (%if1 bits 0-4) ───────────────────────────────
# NOT the rune pouch.  These are the Runecrafting essence pouches —
# dump.obj gives 5509 name="Small pouch", desc="...for storing
# essence".  The rune pouch is bh_rune_pouch 12791 /
# divine_rune_pouch 27281 and lives in magic_rune_manager.py.
#
# [proc,bankside_extraop] uses %if1 only to swap the op STRING:
#   $string = oc_param($obj, param_595)     -> "Fill"
#   if (testbit(%if1, N)) { $string = "Empty"; }
# Obj 5509 carries param=param_595,Fill, so the bit does not enable
# the op — it flips Fill to Empty.
#
# Bit order is [proc,bankside_extraop]'s case order, and the degraded
# variants share their parent's bit (its switch lists them in the same
# case).  dump.varbit for the count varbits; all five are server-owned,
# so unlike bankcert there is no client write to mirror.
#                      obj      count varbit  base varp / bits
_ESSENCE_POUCH_BITS = (
    (5509,  603),      # rcu_pouch_small      abyssal_pouches1  0-2
    (5510,  604),      # rcu_pouch_medium     abyssal_pouches1  3-8
    (5512,  605),      # rcu_pouch_large      abyssal_pouches1  9-17
    (5514,  606),      # rcu_pouch_giant      abyssal_pouches1  18-29
    (26784, 13682),    # rcu_pouch_colossal   abyssal_pouches3  0-5
)

# Degraded variants, mapped to the same bit as their parent —
# [proc,bankside_extraop] lists each alongside its parent in one case,
# e.g. `case rcu_pouch_medium, rcu_pouch_medium_degrade`.  Small has no
# degraded form.
_ESSENCE_POUCH_DEGRADE = {5511: 5510, 5513: 5512,
                          5515: 5514, 26786: 26784}

_ESSENCE_POUCH_OBJS = (frozenset(o for o, _ in _ESSENCE_POUCH_BITS)
                       | frozenset(_ESSENCE_POUCH_DEGRADE))

PARAM_WEAR_OP_INDEX = 148   # dump.param: type=int, default=2
PARAM_STATIC_EXTRAOP = "param_595"   # type=string, default empty

# rsmod uses content.food || content.potion.  Rev 239 exposes no such
# content group — categories are fine-grained (category_58 is cooked
# fish, 51 members; potions are category_69) — so this is derived from
# the COMPLETE set of distinct iop1 verbs in dump.obj instead.  The
# client renders oc_iop($obj, 1) regardless, so whatever the bit
# surfaces is the item's own label.
#
# Eat 341, Drink 809, Heal 4 (bandages: Castle Wars / Soul Wars / ToB /
# VMQ3), Consume 2 (Saradomin's light, Scarred scraps), Chew 1 (rotten
# onion), Chomp 1 (rotten turnip).  It is a RULE, not a derivation.
_CONSUME_OPS = frozenset(("eat", "drink", "heal", "consume",
                          "chew", "chomp"))


def _has_wear_op(server, obj_id):
    """[rsmod setBanksideExtraOps]

        val wearBit = type.wearpos1 != -1
        if (wearBit) {
            val i = type.param(params.wear_op_index)
            if (type.hasInvOp(i)) wearBits = wearBits or (1 shl slot)
        }

    The wearpos gate is load-bearing.  param_148 defaults to 2, and
    iop2 is Wear/Wield/Equip on 5278 objs but also "Check steps" on 884
    clue scrolls, plus Check, Remove-one, Open, Empty.  Without the
    gate every clue scroll would offer "Check steps" in the bank.
    """
    defn = bank_item_forms.objdef(server, obj_id)
    if defn is None or not defn.raw.get("wearpos"):
        return False
    idx = defn.param_int(PARAM_WEAR_OP_INDEX, 2)
    if idx < 1:
        return False
    return bool(defn.raw.get(f"iop{idx}"))


def _is_consumable(server, obj_id):
    """iop1 is a consumption verb.  See _CONSUME_OPS."""
    defn = bank_item_forms.objdef(server, obj_id)
    if defn is None:
        return False
    return (defn.raw.get("iop1", "").strip().lower() in _CONSUME_OPS)


def _has_static_extra_op(server, obj_id):
    """param_595 — a fixed extra-op string on the obj.  The CS2 keeps
    it in preference to any computed op, so those slots are skipped.
    [rsmod: extraOpText.isNotBlank() -> continue]"""
    defn = bank_item_forms.objdef(server, obj_id)
    if defn is None:
        return False
    return bool(defn.params.get(PARAM_STATIC_EXTRAOP, "").strip())


def refresh_side_ops(session, server):
    """[rsmod Player.setBanksideExtraOps]

    Recompute the per-slot masks for bankside:items.  Cheap to call —
    set_varp only marks dirty on an actual change.

    No ordering constraint against inv_send: bankside_init wires
    if_setonvartransmit over {..., if1, if2, if3, if4, ...}, so any
    change to these rebuilds the panel by itself.
    """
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
        if _has_wear_op(server, obj_id):       # wear wins, per rsmod
            wear_bits |= 1 << slot
        elif obj_id == OBJ_LOOTING_BAG or _is_consumable(server,
                                                         obj_id):
            # if3 renders oc_iop(obj, 1) — "Eat"/"Drink" on a
            # consumable, "Open" on obj 11941.  One mask, because
            # [proc,bankside_extraop] makes no distinction: the
            # looting bag is absent from its switch_obj and takes the
            # default branch.
            consume_bits |= 1 << slot

    # if1 is keyed by OBJ TYPE, not by slot — [proc,bankside_extraop]
    # switches on the obj — so it is computed from the pouch count
    # varbits rather than from the backpack scan above, and is set
    # whether or not the pouch is currently held.
    #
    # DIVERGENCE: [proc,inventory_op_override] decides the INVENTORY op
    # with ~script3197(count, capacity, type), which also returns false
    # when the pouch is full or holds essence the backpack has none of.
    # The bank's rule is not in the cache.  count > 0 is script3197's
    # own `count = 0 -> Fill` branch and is the reading that makes the
    # op useful here: "Empty" whenever there is something to empty.
    special_bits = 0
    for bit, (_obj, count_varbit) in enumerate(_ESSENCE_POUCH_BITS):
        if session.varps.get_varbit(count_varbit) > 0:
            special_bits |= 1 << bit

    session.varps.set_varp(VARP_IF2_WEAR, wear_bits)
    session.varps.set_varp(VARP_IF3_CONSUMABLE, consume_bits)
    session.varps.set_varp(VARP_IF1_SPECIAL, special_bits)
    # Bit 5 is the coal bag (obj 12019).  Still zero, and not an
    # oversight: there is NO coal bag container or count anywhere in the
    # cache — inv.sym, varbit.sym and varp.sym are all empty for it — so
    # its storage has to be chosen rather than derived.
    #
    # if4 stays zeroed too; it is a per-slot "Fill" mask with no rsmod
    # equivalent and nothing populates it yet.
    session.varps.set_varp(VARP_IF4_FILL, 0)


def on_side_extra_op(session, server, equip_ctx, slot):
    """[rsmod BankInvScript.clickBanksideExtraOp]

    rsmod: wearable -> opHeld2(slot), consumable -> opHeld1(slot).

    equip_from_inv is the same entry point the normal inventory "Wear"
    click uses (HeldOpScript -> HeldInteractions.interact ->
    equip_from_inv) and calls after_equipment_change itself
    (combat_equipment_ops.py:210), so appearance, bonuses, combat tab
    and autocast are all handled.

    The consumable branch is INTENTIONALLY INERT: the op is shown so
    the menu matches live, but there is no eating system to route to.
    When one exists, this is the only place that changes — the mask is
    already correct.  No chat message; a message would imply the game
    had an opinion.
    """
    backpack = _get_inv(session)
    entry = backpack[slot] if 0 <= slot < backpack.size else None
    if entry is None:
        inv_send(session, backpack)      # resync
        return
    obj_id = entry[0]

    if _has_wear_op(server, obj_id):
        if equip_ctx is None:
            logger.warning(f"[{session.username}] bank extra op: no "
                           f"EquipCtx — cannot equip")
            return
        from api.inv_plugin.combat_equipment_ops import equip_from_inv
        equip_from_inv(equip_ctx, session, slot)
        # rsmod re-runs setBanksideExtraOps after a successful equip.
        refresh_side_ops(session, server)
        return

    if obj_id == OBJ_LOOTING_BAG:
        open_view(session, server, obj_id)
        return

    if obj_id in _ESSENCE_POUCH_OBJS:
        # INTENTIONALLY INERT, on the same grounds as the consumable
        # branch below.  Filling and emptying an essence pouch is a
        # Runecrafting feature — its own degradation curve, essence
        # types and level-gated capacity, reachable from the inventory
        # via iop1/iop3 with no bank involved.  rsmod models the
        # bankside extra op as a shortcut to the item's own held op
        # (clickBanksideExtraOp -> opHeld1/opHeld2), so when a pouch
        # system exists this becomes a call into it and nothing else
        # here changes.
        #
        # The bit set in refresh_side_ops is what makes the menu
        # correct in the meantime: "Empty" on a pouch with contents,
        # "Fill" on an empty one.  No chat message — a message would
        # imply the game had an opinion.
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
