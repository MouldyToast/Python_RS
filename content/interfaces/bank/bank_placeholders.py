from api.bank import bank_item_forms, bank_storage
from api.bank.bank_transactions import VARBIT_LEAVE_PLACEHOLDERS
from api.config import refs
from api.player_output.ui_api import confirm_overlay
from api.script.script_dsl import on_modal_button
from .bank_controls import BANK_MODAL
from engine.game.inv import INV_BANK, get_inv, inv_send

IFACE_BANKMAIN = refs.interfaces.bankmain
COMP_POPUP = refs.components.bankmain_popup

COMP_PLACEHOLDER_TOGGLE = refs.components.bankmain_placeholder.child
COMP_RELEASE_PLACEHOLDERS = refs.components.bankmain_release_placeholders.child


def _on_placeholder_toggle(session, op):
    current = session.varps.get_varbit(VARBIT_LEAVE_PLACEHOLDERS)
    session.varps.set_varbit(VARBIT_LEAVE_PLACEHOLDERS, 1 - current)


def _release_placeholders(session, server, confirmed):
    if not confirmed:
        return
    bank = get_inv(session, INV_BANK)
    if bank_storage.remove_all_placeholders(server, bank):
        inv_send(session, bank)


def _on_release_placeholders(session, server):
    bank = get_inv(session, INV_BANK)
    if not any(item and bank_item_forms.is_placeholder(server, item[0]) for item in bank):
        return False
    confirm_overlay(
        session, COMP_POPUP,
        "Release all placeholders?",
        "This option will release <col=ffb83f>all</col> the "
        "placeholders throughout your <col=ffb83f>whole bank</col>."
        "<br><br>Are you sure?",
        "<col=ff0000>Cancel</col>",
        "<col=0dc10d>Release them all</col>",
        lambda confirmed: _release_placeholders(session, server, confirmed))


def register_handlers(bus, server):
    on_modal_button(bus, (IFACE_BANKMAIN, COMP_PLACEHOLDER_TOGGLE), BANK_MODAL, _on_placeholder_toggle)
    on_modal_button(bus, (IFACE_BANKMAIN, COMP_RELEASE_PLACEHOLDERS), BANK_MODAL,
                    lambda session, op: _on_release_placeholders(session, server))
