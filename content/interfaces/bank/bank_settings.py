"""Persistent mirrors for the bank settings menu and deposit-box toggle.

Ownership reference: TSPS main 189997cfebbc4fb77bbbb58ede30253942d258b1,
server/plugins/interface/BankSettings.plugin.js (TOGGLES, menuClick ->
menuButton -> save). Python_RS preserves its existing PlayerVarps-based
persistence and Op1 guard, rather than TSPS's separate saved attributes
or prompt cancellation behavior. The bank supplies its current side-op
refresh callback; no reverse import of the bank interface is necessary.
"""

from api.config import refs
from api.script.script_dsl import on_if_button_id

IFACE_BANKMAIN = refs.interfaces.bankmain

# ── settings toggles ──────────────────────────────────────────────
# 12:130 .. 12:139.  The bank menu init scripts (including
# bankmenu_littletoggles_init, 1428) wire these at load with
#     if_setonop("script<N>(event_op, $component, cc_getid)", $comp)
# and each op script gates Op1, flips its varbit and redraws:
#     if ($int0 ! 1) { return; }
#     %<varbit> = calc(1 - %<varbit>);
#     ~<redraw>($component);
# The CLIENT owns the value and relabels the button itself.  Same
# shape as the notes toggle: mirror the flip in the server's copy.
#
# All ten are single-bit in dump.varbit (startbit == endbit), so
# `1 - x` and `0 if current else 1` are the same operation.
# All ten carry transmitop=1 in rev243 bankmain.if3 — NO grant.
#
# rsmod BankSettingsScript.kt:47-51 has only the first five; the
# other five post-date it and are present in the rev243 CS2.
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

# The only toggle that does more than mirror.  rsmod's
# toggleInvItemOptions (BankSettingsScript.kt:79-82) flips the var
# then re-runs setBanksideExtraOps.
COMP_SIDEOPS_TOGGLE = refs.components.bankmain_sideops_toggle.child

# Keep the bank-item-options varbit with its settings controls.
VARBIT_BANKOPS_ON = refs.varbits.bank_bankops_toggle_on


def on_setting_toggle(session, server, child, varbit, op, *, refresh_side_ops):
    """[rsmod BankSettingsScript.kt:47-51 + toggleInvItemOptions]

    One handler for all ten.  The client has ALREADY flipped the
    varbit and relabelled the button — the menu toggle scripts do
    `%<varbit> = calc(1 - %<varbit>)` with no server round trip — so
    this mirrors it, exactly as _on_note_toggle does for bankcert.

    The op gate mirrors the CS2's own `if ($int0 ! 1) { return; }`.
    It is belt-and-braces: transmitop=1 permits Op1 alone, so nothing else
    can arrive.

    Echoing the varbit back is what makes the setting persist — it
    rides the varps map into the save file — and is harmless for the
    bit itself, which the client already holds. Keep the other bits
    of the shared varp intact.
    """
    if op != 1:
        return
    current = session.varps.get_varbit(varbit)
    session.varps.set_varbit(varbit, 0 if current else 1)

    # rsmod toggleInvItemOptions re-runs setBanksideExtraOps after the
    # flip.  The masks themselves do NOT depend on the varbit —
    # PlayerExtensions.kt:38-83 has no gate, and the suppression lives
    # in [proc,bankside_extraop]'s opening
    #     if (%bank_hidesideops = 1) { return(""); }
    # — so this is a refresh, not a recompute.  Kept because rsmod
    # does it and because it costs nothing: set_varp only marks dirty
    # on an actual change.
    if child == COMP_SIDEOPS_TOGGLE:
        refresh_side_ops(session, server)


def register_handlers(bus, server, refresh_side_ops):
    """Register each original toggle in its original order."""
    for _child, _varbit in COMP_SETTING_TOGGLES.items():
        on_if_button_id(bus, IFACE_BANKMAIN, _child,
                        lambda session, op=1, _ch=_child,
                        _vb=_varbit, _s=server, **_:
                            on_setting_toggle(session, _s, _ch, _vb, op,
                                              refresh_side_ops=refresh_side_ops))
