import logging

from api.bank import bank_storage
from api.bank.bank_storage import BANK_DEFAULT_CAPACITY, BANK_PURCHASABLE_CAPACITY
from api.config import refs
from api.player_output.interfaces import pack_combined
from api.player_output.output import _flush_varps
from api.player_output.ui_api import display_modal_inventories, if_open_main_side_pair, if_set_text, run_client_script
from api.script.script_dsl import modal_open, on_op_loc_generic, on_op_npc_generic
from engine.events.event_bus import PluginScript
from engine.game.inv import INV_BANK, INV_WORN, _get_inv, get_inv, inv_send

from . import (bank_controls, bank_fillers, bank_incinerator, bank_item_ops, bank_looting_bag,
               bank_placeholders, bank_reorder, bank_settings, bank_side_ops,
               bank_side_view, bank_storage_popup, bank_tabs, bank_tutorial, bank_worn,
               deposit_box, group_storage, slot_locks)
from .bank_controls import BANK_MODAL, _OP_SLOTS

logger = logging.getLogger("rsprox.content.bank")

IFACE_BANKMAIN, IFACE_BANKSIDE = BANK_MODAL
COMP_POPUP = refs.components.bankmain_popup
COMP_CAPACITY_TEXT = refs.components.bankmain_capacity
COMP_CAPACITY_LAYER = refs.components.bankmain_capacity_layer
COMP_TOOLTIP = refs.components.bankmain_tooltip
CS2_TOOLTIP = refs.client_scripts.bank_capacity_explanation


def _grant_bank_events(session, bank, backpack):
    bank_item_ops.grant_events(session, bank, backpack)
    bank_tabs.grant_events(session, bank)
    bank_worn.grant_events(session, backpack)
    bank_incinerator.grant_events(session, bank)


def is_bank_open(session):
    return modal_open(session, BANK_MODAL)


def _send_capacity(session):
    capacity = bank_storage.bank_capacity(session)
    if_set_text(session, COMP_CAPACITY_TEXT, str(capacity))
    run_client_script(
        session, CS2_TOOLTIP,
        f"Members' capacity: {BANK_DEFAULT_CAPACITY}<br>"
        f"A banker can sell you up to "
        f"{BANK_PURCHASABLE_CAPACITY} more.",
        pack_combined(*COMP_CAPACITY_LAYER),
        pack_combined(*COMP_TOOLTIP))


def open_bank(session, server, *, tutorial=False):
    bank = get_inv(session, INV_BANK)
    if not tutorial and not is_bank_open(session):
        session.varps.set_varbit(refs.varbits.bank_withdrawnotes, 0)
    bank_side_view.set_view(session, bank_side_view.VIEW_ITEMS)
    _flush_varps(session)
    if_open_main_side_pair(session, *BANK_MODAL, transparency=-2, read_only=tutorial,
                           on_close=bank_tutorial.close_tutorial if tutorial else bank_controls.close_search)
    if tutorial:
        display_modal_inventories(session, bank)
        return

    _grant_bank_events(session, bank, _get_inv(session))
    _send_capacity(session)
    bank_side_ops.refresh_side_ops(session, server)
    bank_storage.compress_bank(session, bank)
    combat = getattr(server, "combat_system", None)
    bank_worn.send_bonuses(session, getattr(combat, "equip_ctx", None))
    display_modal_inventories(session, bank)
    inv_send(session, get_inv(session, INV_WORN))
    logger.info("[%s] bank opened (%s/%s used)", session.username, bank.occupied_space(), bank.size)


class BankOpenScript(PluginScript):
    def startup(self, bus, server):
        combat = getattr(server, "combat_system", None)
        equip_ctx = getattr(combat, "equip_ctx", None) if combat else None
        if equip_ctx is None:
            logger.warning("bank: no EquipCtx — 'Deposit worn items' "
                           "and the Wear side-op will not work")

        def bank_action(session, **_):
            open_bank(session, server)

        for op in _OP_SLOTS:
            on_op_loc_generic(bus, op, "bank", bank_action)
            on_op_npc_generic(bus, op, "bank", bank_action)

        bank_item_ops.register_grid_handlers(bus, server, equip_ctx)
        bank_controls.register_handlers(bus)
        bank_settings.register_handlers(bus, server, bank_side_ops.refresh_side_ops)
        bank_placeholders.register_handlers(bus, server)
        slot_locks.register_handlers(bus, COMP_POPUP)
        bank_tabs.register_handlers(bus, server)
        bank_reorder.register_handlers(bus, server)
        bank_controls.register_swap_handler(bus)
        bank_worn.register_handlers(bus, server, equip_ctx, deposit=bank_item_ops.deposit,
                                    refresh_side_ops=bank_side_ops.refresh_side_ops)
        bank_fillers.register_handlers(bus)
        bank_incinerator.register_handlers(bus, server)
        deposit_box.register_handlers(bus, server, equip_ctx)
        bank_tabs.register_search_handler(bus)
        bank_item_ops.register_deposit_handler(bus, server)
        bank_worn.register_deposit_handler(bus, server, equip_ctx,
                                           deposit_all=bank_item_ops.deposit_all)
        bank_looting_bag.register_handlers(bus, server, deposit_all=bank_item_ops.deposit_all)
        bank_storage_popup.register_popup_handlers(bus, server)
        group_storage.register_handlers(bus, server, open_bank)
        bank_storage_popup.register_potionstore_handler(bus)
        bank_tutorial.register_handlers(bus, server, open_bank)
