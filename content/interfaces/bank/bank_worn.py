import logging

from api.bank import bank_transactions
from api.config import refs
from api.player_output.interfaces import IfEvent, pack_combined
from api.player_output.ui_api import if_set_events, if_set_text, mes, run_client_script
from api.script.script_dsl import on_inventory_button, on_modal_button
from engine.game.inv import INV_BANK, INV_WORN, _get_inv, get_inv, inv_refresh, inv_send
from .bank_controls import BANK_MODAL, _OP_EXAMINE_SIDE, _examine, _ops

logger = logging.getLogger("rsprox.content.bank")

IFACE_BANKMAIN = refs.interfaces.bankmain
IFACE_BANKSIDE = refs.interfaces.bankside
COMP_TOOLTIP = refs.components.bankmain_tooltip
COMP_DEPOSIT_WORN = refs.components.bankmain_depositworn.child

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
COMP_EXTRA_QUIVER_AMMO = refs.components.bankmain_extra_quiver_ammo.child

COMP_SIDE_WORNOPS = refs.components.bankside_wornops


CS2_STAT_TOOLTIP = refs.client_scripts.stat_group_tooltip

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


WORN_EVENTS = _ops(1, 9, 10) | IfEvent.Depth1 | IfEvent.DragTarget


def grant_events(session, backpack):
    if_set_events(session, COMP_SIDE_WORNOPS, 0, backpack.size - 1, WORN_EVENTS)


def on_deposit_worn(session, server, equip_ctx, *, deposit_all):
    worn = get_inv(session, INV_WORN)
    if not deposit_all(session, server, worn):
        return
    inv_refresh(session, get_inv(session, INV_BANK))

    if equip_ctx is None:
        inv_send(session, worn)
        logger.warning(f"[{session.username}] deposit worn: no EquipCtx "
                       f"— appearance and bonuses NOT updated")
        return
    from api.inv_plugin.combat_equipment_ops import after_equipment_change
    after_equipment_change(equip_ctx, session)


def send_bonuses(session, equip_ctx):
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

    run_client_script(session, CS2_STAT_TOOLTIP,
                      pack_combined(*COMP_TOOLTIP),
                      pack_combined(12, 99),
                      _UNDEAD_TOOLTIP)


def _deposit_one(session, server, from_inv, slot):
    moved, error = bank_transactions.deposit_one(session, server, from_inv, slot)
    if error is not None:
        mes(session, error)
    return moved


def on_worn_slot_op(session, server, equip_ctx, wearpos, op, *, refresh_side_ops):
    if op not in (1, 2, _OP_EXAMINE_SIDE):
        return
    worn = get_inv(session, INV_WORN)
    entry = worn[wearpos] if 0 <= wearpos < worn.size else None
    if entry is None:
        return

    if op == 2:
        if not _deposit_one(session, server, worn, wearpos):
            return
        inv_refresh(session, get_inv(session, INV_BANK))
        inv_send(session, worn)
        if equip_ctx is not None:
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
    from api.inv_plugin.combat_equipment_ops import handle_worn_click
    handle_worn_click(equip_ctx, session, wearpos, op)
    if op != _OP_EXAMINE_SIDE:
        send_bonuses(session, equip_ctx)
        refresh_side_ops(session, server)


def on_side_worn_op(session, server, equip_ctx, op, sub, *, deposit, refresh_side_ops):
    backpack = _get_inv(session)
    if op == _OP_EXAMINE_SIDE:
        _examine(session, server, backpack, sub)
        return
    if op == 9:
        deposit(session, server, sub, backpack[sub][1])
        send_bonuses(session, equip_ctx)
        return

    if op == 1:
        if equip_ctx is None:
            logger.warning(f"[{session.username}] bank worn wear: no "
                           f"EquipCtx")
            return
        from api.inv_plugin.combat_equipment_ops import equip_from_inv
        equip_from_inv(equip_ctx, session, sub)
        refresh_side_ops(session, server)
        send_bonuses(session, equip_ctx)
        return

    logger.info(f"[{session.username}] bank: unhandled worn-side op "
                f"{op} sub={sub}")


def register_worn_slots(bus, modal, slots, server, equip_ctx, refresh_side_ops):
    for child, wearpos in slots.items():
        on_modal_button(bus, (modal[0], child), modal,
                        lambda session, op, wearpos=wearpos: on_worn_slot_op(
                            session, server, equip_ctx, wearpos, op, refresh_side_ops=refresh_side_ops),
                        ops=(1, 2, 10))


def register_handlers(bus, server, equip_ctx, *, deposit, refresh_side_ops):
    register_worn_slots(bus, BANK_MODAL, {**COMP_WORN_SLOTS, COMP_EXTRA_QUIVER_AMMO: 13},
                        server, equip_ctx, refresh_side_ops)

    def worn_side(session, op, sub):
        on_side_worn_op(session, server, equip_ctx, op, sub,
                        deposit=deposit, refresh_side_ops=refresh_side_ops)

    on_inventory_button(bus, COMP_SIDE_WORNOPS, BANK_MODAL, _get_inv, worn_side)


def register_deposit_handler(bus, server, equip_ctx, *, deposit_all):
    on_modal_button(bus, (IFACE_BANKMAIN, COMP_DEPOSIT_WORN), BANK_MODAL,
                    lambda session, op: on_deposit_worn(session, server, equip_ctx, deposit_all=deposit_all))
