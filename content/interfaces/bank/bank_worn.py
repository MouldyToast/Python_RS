"""Personal-bank worn panel and shared deposit-box equipment actions.

TSPS main 189997cfebbc4fb77bbbb58ede30253942d258b1:
Bank.handleBankWidget -> equipFromSide / wornSlotAction / depositItems,
with EquipPacketListener and Equipment owning equipment mutation and refresh.
Python_RS retains its existing combat_equipment_ops and bank_transactions
paths, including the precise per-op feedback and refresh differences.

Revision 243: bankmain 12:68-78, 12:119 (quiver), 12:49 (bulk),
bankside 15:4, bank_depositbox 192; wear_updateslot, bankside_worn_drawitem
(3327) and bankmain_viewbuttons (3276). The view toggle is client-only.
"""

import logging

from api.bank import bank_transactions
from api.config import refs
from api.player_output.interfaces import IfEvent, pack_combined
from api.player_output.ui_api import if_set_events, if_set_text, mes, run_client_script
from api.script.script_dsl import on_if_button_id
from engine.game.inv import INV_BANK, INV_WORN, _get_inv, get_inv, inv_send
from .bank_controls import _OP_EXAMINE_SIDE, _examine, _ops

logger = logging.getLogger("rsprox.content.bank")

IFACE_BANKMAIN = refs.interfaces.bankmain
IFACE_BANKSIDE = refs.interfaces.bankside
COMP_TOOLTIP = refs.components.bankmain_tooltip
COMP_DEPOSIT_WORN = refs.components.bankmain_depositworn.child         # bankmain:depositworn "Deposit worn items"

# ── worn view ─────────────────────────────────────────────────────
# The eleven visible equipment slots.  All carry events=1030 in
# bankmain.if3 — Op1|Op2|Op10, i.e. 2 + 4 + 1024 — so they send
# WITHOUT a grant, and 12:61 wornitems_container is only their parent
# layer.  The handover lists 12:61 as needing a grant; it does not.
COMP_WORN_SLOTS = {
    refs.components.bankmain_wornslot0.child: 0,
    refs.components.bankmain_wornslot1.child: 1,
    refs.components.bankmain_wornslot2.child: 2,
    refs.components.bankmain_wornslot3.child: 3,
    refs.components.bankmain_wornslot4.child: 4,
    refs.components.bankmain_wornslot5.child: 5,
    refs.components.bankmain_wornslot7.child: 7,
    refs.components.bankmain_wornslot9.child: 9,
    refs.components.bankmain_wornslot10.child: 10,
    refs.components.bankmain_wornslot12.child: 12,
    refs.components.bankmain_wornslot13.child: 13,
}
COMP_EXTRA_QUIVER_AMMO = refs.components.bankmain_extra_quiver_ammo.child        # same events=1030

# rsmod bank_components.worn_inventory — the BACKPACK as shown while
# the worn view is up.  type=layer, hide=yes, no static events, so
# this one does need a grant.
COMP_SIDE_WORNOPS = refs.components.bankside_wornops         # bankside:wornops

# 12:107 bankmain:wornitems_button is DELIBERATELY absent.
# [proc,bankmain_viewbuttons] performs the whole items/worn switch
# client-side — every if_sethide, the relabel, and %bank_wornmode —
# and rebinds its own op with if_setonop.  The component carries no
# events= and we grant it none, so the click never reaches us.

# rsmod ClientScripts.statGroupTooltip:
#   runClientScript(7065, tooltip.packed, container.packed, text)
# NOTE the argument order differs from CS2_TOOLTIP (1495), which is
# (text, container, tooltip).
CS2_STAT_TOOLTIP = refs.client_scripts.stat_group_tooltip

# [rsmod Player.setBankWornBonuses].  Left: the interface-84 component
# equipment_bonus_texts keys its dict by.  Right: bankmain's
# equivalent.  Pairing them explicitly rather than by dict order keeps
# this correct if equipment_bonus_texts is ever reordered.
#
# NOT transposed.  content/interfaces/equipment_tab.py swaps magicdef/rangedef on
# interface 84; setBankWornBonuses writes "Range:" to bankmain:rangedef
# and "Magic:" to bankmain:magicdef with no swap.  See the patch notes.
_WORN_BONUS_COMPS = (
    ("equipment_stabatt", refs.components.bankmain_stabatt),
    ("equipment_slashatt", refs.components.bankmain_slashatt),
    ("equipment_crushatt", refs.components.bankmain_crushatt),
    ("equipment_magicatt", refs.components.bankmain_magicatt),
    ("equipment_rangeatt", refs.components.bankmain_rangeatt),
    ("equipment_attackspeedbase", refs.components.bankmain_attackspeedbase),
    ("equipment_attackspeedactual", refs.components.bankmain_attackspeedactual),
    ("equipment_stabdef", refs.components.bankmain_stabdef),
    ("equipment_slashdef", refs.components.bankmain_slashdef),
    ("equipment_crushdef", refs.components.bankmain_crushdef),
    ("equipment_rangedef", refs.components.bankmain_rangedef),
    ("equipment_magicdef", refs.components.bankmain_magicdef),
    ("equipment_meleestrength", refs.components.bankmain_meleestrength),
    ("equipment_rangestrength", refs.components.bankmain_rangestrength),
    ("equipment_magicdamage", refs.components.bankmain_magicdamage),
    ("equipment_prayer", refs.components.bankmain_prayer),
    ("equipment_typemultiplier", refs.components.bankmain_typemultiplier),
    ("equipment_slayermultiplier", refs.components.bankmain_slayermultiplier),
)

_UNDEAD_TOOLTIP = (
    "Increases your effective accuracy and damage against undead "
    "creatures. For multi-target Ranged and Magic attacks, this "
    "applies only to the primary target. It does not stack with the "
    "Slayer multiplier."
)


def grant_events(session, backpack):
    """Grant the dynamic worn-side backpack grid."""
    # bankside:wornops — the backpack grid the worn view swaps in.
    # type=layer, hide=yes, no static events, children cc_created, so
    # this needs a grant where the eleven worn SLOTS on bankmain do
    # not (they carry events=1030 in the .if3).
    # rsmod: Op1 wear, Op9 deposit, Op10 examine, Depth1, DragTarget.
    if_set_events(session, COMP_SIDE_WORNOPS,
                  0, backpack.size - 1,
                  _ops(1, 9, 10) | IfEvent.Depth1 | IfEvent.DragTarget)


def on_deposit_worn(session, server, equip_ctx, *, deposit_all):
    """[rsmod BankInvScript.depositWorn]

    rsmod snapshots each wearpos, deposits, then fires
    notifyWornUnequip for every slot that changed.  Our equivalent is
    one call to after_equipment_change, which covers appearance,
    bonuses, the combat tab, autocast reload and disarming the spec.

    Without it the player deposits their gear and keeps wearing it on
    screen, with stale bonuses and an armed spec for a weapon they no
    longer hold.
    """
    worn = get_inv(session, INV_WORN)
    if not deposit_all(session, server, worn):
        return
    inv_send(session, get_inv(session, INV_BANK))

    if equip_ctx is None:
        # Degrade rather than raise inside a click handler.
        inv_send(session, worn)
        logger.warning(f"[{session.username}] deposit worn: no EquipCtx "
                       f"— appearance and bonuses NOT updated")
        return
    # Sends invs 93 and 94 itself, so the bank was the only extra send.
    from api.inv_plugin.combat_equipment_ops import after_equipment_change
    after_equipment_change(equip_ctx, session)


def send_bonuses(session, equip_ctx):
    """[rsmod Player.setBankWornBonuses]

    combat_equipment_ops.equipment_bonus_texts already computes every
    one of these for the equipment-stats interface, including the
    magic-damage arithmetic (Tumeken's x3, Virtus additive) — so this
    reads its output and re-points each line at bankmain's copy of the
    same panel rather than recomputing.

    The lookup goes through `components` by attribute name so that a
    line renamed on interface 84 fails loudly here instead of silently
    dropping a stat.
    """
    if equip_ctx is None:
        return
    from api.config.refs import components
    from api.inv_plugin.combat_equipment_ops import equipment_bonus_texts

    texts = equipment_bonus_texts(equip_ctx, session)
    for name, dst in _WORN_BONUS_COMPS:
        src = getattr(components, name, None)
        if src is None:
            logger.warning(f"bank worn bonuses: components.{name} is "
                           f"gone — {dst} not sent")
            continue
        text = texts.get(src)
        if text is None:
            logger.warning(f"bank worn bonuses: no text for {name}")
            continue
        if_set_text(session, dst, text)

    # rsmod attaches this to the Undead line only.
    run_client_script(session, CS2_STAT_TOOLTIP,
                      pack_combined(*COMP_TOOLTIP),
                      pack_combined(12, 99),
                      _UNDEAD_TOOLTIP)


def _deposit_one(session, server, from_inv, slot):
    """Deposit an entire worn/container slot, retaining the caller's feedback."""
    moved, error = bank_transactions.deposit_one(session, server, from_inv, slot)
    if error is not None:
        mes(session, error)
    return moved


def on_worn_slot_op(session, server, equip_ctx, wearpos, op, *, refresh_side_ops):
    """[rsmod BankInvScript.wornOp]

    Op1 removes to the backpack and Op10 examines — both of which
    WornInteractions already does for the
    equipment tab, including the worn-op bus dispatch.  Op2 is the
    bank-only one: straight from the worn slot into the bank.
    """
    worn = get_inv(session, INV_WORN)
    entry = worn[wearpos] if 0 <= wearpos < worn.size else None
    if entry is None:
        return

    if op == 2:                       # Deposit
        if not _deposit_one(session, server, worn, wearpos):
            return
        inv_send(session, get_inv(session, INV_BANK))
        inv_send(session, worn)
        if equip_ctx is not None:
            # rsmod fires notifyWornUnequip; ours is the one call that
            # covers appearance, bonuses, combat tab and autocast.
            from api.inv_plugin.combat_equipment_ops import (
                after_equipment_change)
            after_equipment_change(equip_ctx, session)
        send_bonuses(session, equip_ctx)
        refresh_side_ops(session, server)
        return

    if equip_ctx is None:
        logger.warning(f"[{session.username}] bank worn op {op}: no "
                       f"EquipCtx")
        return
    if op == 10:
        server.worn_interactions.examine(session, worn, wearpos)
    else:
        server.worn_interactions.interact(session, worn, wearpos, op)
    if op != _OP_EXAMINE_SIDE:
        send_bonuses(session, equip_ctx)
        refresh_side_ops(session, server)


def on_side_worn_op(session, server, equip_ctx, op, sub, *, deposit, refresh_side_ops):
    """[rsmod BankInvScript.wornInvOp] — the backpack grid while the
    worn view is showing.  Op1 equips, Op9 deposits, Op10 examines.

    Note the ops differ from bankside:items, where Op1 is unused and
    the deposit ops run 2..8.  Same container, different panel.
    """
    backpack = _get_inv(session)
    if op == _OP_EXAMINE_SIDE:
        _examine(session, server, backpack, sub)
        return
    entry = backpack[sub] if 0 <= sub < backpack.size else None
    if entry is None:
        inv_send(session, backpack)
        return

    if op == 9:                       # Deposit
        deposit(session, server, sub, entry[1])
        send_bonuses(session, equip_ctx)
        return

    if op == 1:                       # Wear
        if equip_ctx is None:
            logger.warning(f"[{session.username}] bank worn wear: no "
                           f"EquipCtx")
            return
        from api.inv_plugin.combat_equipment_ops import equip_from_inv
        equip_from_inv(equip_ctx, session, sub)
        # rsmod re-runs both only when the equip replaced something;
        # running them unconditionally costs one varp compare each.
        refresh_side_ops(session, server)
        send_bonuses(session, equip_ctx)
        return

    logger.info(f"[{session.username}] bank: unhandled worn-side op "
                f"{op} sub={sub}")


def register_handlers(bus, server, equip_ctx, *, deposit, refresh_side_ops):
    """Register worn slots and worn-side grid in their original order."""
    # Worn slots.  events=1030 in bankmain.if3 — no grant.  These
    # are whole components, not a grid, so the wearpos is baked
    # into the registration rather than read off comsub.
    for _child, _wearpos in COMP_WORN_SLOTS.items():
        on_if_button_id(bus, IFACE_BANKMAIN, _child,
                        lambda session, op=1, _wp=_wearpos,
                        _s=server, _c=equip_ctx, **_:
                            on_worn_slot_op(session, _s, _c,
                                             _wp, op,
                                               refresh_side_ops=refresh_side_ops))
    on_if_button_id(bus, IFACE_BANKMAIN, COMP_EXTRA_QUIVER_AMMO,
                    lambda session, op=1, _s=server,
                    _c=equip_ctx, **_:
                        on_worn_slot_op(session, _s, _c, 13, op,
                                        refresh_side_ops=refresh_side_ops))

    # bankside:wornops — the backpack under the worn view.
    on_if_button_id(bus, IFACE_BANKSIDE, COMP_SIDE_WORNOPS[1],
                    lambda session, op=1, sub=-1, _s=server,
                    _c=equip_ctx, **_:
                        on_side_worn_op(session, _s, _c, op, sub,
                                        deposit=deposit,
                                        refresh_side_ops=refresh_side_ops))


def register_deposit_handler(bus, server, equip_ctx, *, deposit_all):
    """Register bulk deposit at its original startup position."""
    on_if_button_id(bus, IFACE_BANKMAIN, COMP_DEPOSIT_WORN,
                    lambda session, _s=server, _c=equip_ctx, **_:
                        on_deposit_worn(session, _s, _c, deposit_all=deposit_all))
