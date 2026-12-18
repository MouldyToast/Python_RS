from api.config import refs
from api.script.script_dsl import on_modal_button
from .bank_controls import BANK_MODAL

COMP_SETTING_TOGGLES = {
    refs.components.bankmain_incinerator_toggle.child: refs.varbits.bank_showincinerator,
    refs.components.bankmain_banktut_toggle.child: refs.varbits.bank_hidebanktut,
    refs.components.bankmain_sideops_toggle.child: refs.varbits.bank_hidesideops,
    refs.components.bankmain_bankops_toggle.child: refs.varbits.bank_bankops_toggle_on,
    refs.components.bankmain_depositinv_toggle.child: refs.varbits.bank_hidedepositinv,
    refs.components.bankmain_depositworn_toggle.child: refs.varbits.bank_hidedepositworn,
    refs.components.bankmain_depositcontainers_toggle.child: refs.varbits.bank_hidedepositcontainers,
    refs.components.bankmain_popup_tab_forgetpos.child: refs.varbits.bank_setting_forget_popup,
    refs.components.bankmain_depositpotion_toggle.child: refs.varbits.bank_depositpotion,
    refs.components.bankmain_chuggingbarrel_toggle.child: refs.varbits.bank_chugging_fill_open,
}


def register_toggles(bus, modal, toggles, refresh=None):
    for child, varbit in toggles.items():
        def toggle(session, op, bit=varbit):
            session.varps.set_varbit(bit, 1 - session.varps.get_varbit(bit))
            if refresh and bit == refs.varbits.bank_hidesideops:
                refresh(session)

        on_modal_button(bus, (modal[0], child), modal, toggle)


def register_handlers(bus, server, refresh_side_ops):
    register_toggles(bus, BANK_MODAL, COMP_SETTING_TOGGLES,
                     lambda session: refresh_side_ops(session, server))
