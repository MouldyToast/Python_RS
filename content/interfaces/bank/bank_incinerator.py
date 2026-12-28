from functools import partial

from api.bank import bank_item_forms, bank_storage
from api.config import refs
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import if_set_events
from api.script.script_dsl import on_inventory_button
from engine.game.inv import INV_BANK, get_inv, inv_send
from .bank_controls import BANK_MODAL

COMP_INCINERATOR_CONFIRM = refs.components.bankmain_incinerator_confirm
INCINERATOR_SUB_OFFSET = 1


def grant_events(session, bank):
    if_set_events(session, COMP_INCINERATOR_CONFIRM, INCINERATOR_SUB_OFFSET, bank.size, IfEvent.Op1)


def register_handlers(bus, server):
    def incinerate(session, op, sub):
        bank = get_inv(session, INV_BANK)
        if bank_item_forms.is_placeholder(server, bank[sub][0]):
            return False
        bank[sub] = None
        bank_storage.bank_slot_freed(session, bank, sub)
        inv_send(session, bank)

    on_inventory_button(bus, COMP_INCINERATOR_CONFIRM, BANK_MODAL, partial(get_inv, inv_id=INV_BANK),
                        incinerate, slot_offset=INCINERATOR_SUB_OFFSET,
                        resync=lambda session, bank, op, slot: inv_send(session, bank, force_full=True))
