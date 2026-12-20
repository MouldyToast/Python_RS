from api.bank import bank_item_forms
from api.bank.bank_transactions import VARBIT_LEAVE_PLACEHOLDERS
from api.config import refs
from api.script.script_dsl import on_modal_button
from .bank_controls import BANK_MODAL, confirm_bank_removal

IFACE_BANKMAIN = refs.interfaces.bankmain

COMP_PLACEHOLDER_TOGGLE = refs.components.bankmain_placeholder.child
COMP_RELEASE_PLACEHOLDERS = refs.components.bankmain_release_placeholders.child


def _on_placeholder_toggle(session, op):
    current = session.varps.get_varbit(VARBIT_LEAVE_PLACEHOLDERS)
    session.varps.set_varbit(VARBIT_LEAVE_PLACEHOLDERS, 1 - current)


def _on_release_placeholders(session, server):
    return confirm_bank_removal(
        session, lambda obj: bank_item_forms.is_placeholder(server, obj),
        "Release all placeholders?",
        "This option will release <col=ffb83f>all</col> the "
        "placeholders throughout your <col=ffb83f>whole bank</col>."
        "<br><br>Are you sure?",
        "<col=0dc10d>Release them all</col>",
        trim_tabs=False)


def register_handlers(bus, server):
    on_modal_button(bus, (IFACE_BANKMAIN, COMP_PLACEHOLDER_TOGGLE), BANK_MODAL, _on_placeholder_toggle)
    on_modal_button(bus, (IFACE_BANKMAIN, COMP_RELEASE_PLACEHOLDERS), BANK_MODAL,
                    lambda session, op: _on_release_placeholders(session, server))
