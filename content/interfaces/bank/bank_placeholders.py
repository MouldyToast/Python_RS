"""Personal-bank placeholder toggle and whole-bank release confirmation.

Ownership reference: TSPS main 189997cfebbc4fb77bbbb58ede30253942d258b1,
Bank.ts handleWidgetAction (PLACEHOLDER_CHILD) and
server/plugins/interface/BankSettings.plugin.js menuButton ->
releasePlaceholders -> confirm -> Bank.releasePlaceholders.
Python_RS retains its existing native rev243 confirmation and delayed
whole-bank compaction on reopen, rather than TSPS's sortItems on release.
The state-only removal lives in api.bank.bank_storage; single-item and
per-tab ops remain with their existing grid and tab dispatchers.
"""

from api.bank import bank_item_forms, bank_storage
from api.bank.bank_transactions import VARBIT_LEAVE_PLACEHOLDERS
from api.config import refs
from api.player_output.ui_api import confirm_overlay
from api.script.script_dsl import on_if_button_id
from engine.game.inv import INV_BANK, get_inv, inv_send

IFACE_BANKMAIN = refs.interfaces.bankmain
COMP_POPUP = refs.components.bankmain_popup

# Both components carry transmitop=1 in rev243 bankmain.if3 — no
# grant. 12:40 is type=graphic with
# opbase=<col=ff9040>Always set placeholders</col>; 12:140 is a
# type=layer whose children bankmenu_releaseplaceholders_draw (1272)
# creates. The op lives on the layer itself, not its children.
COMP_PLACEHOLDER_TOGGLE = refs.components.bankmain_placeholder.child   # bankmain:placeholder
COMP_RELEASE_PLACEHOLDERS = refs.components.bankmain_release_placeholders.child  # bankmain:release_placeholders


def _on_placeholder_toggle(session, op):
    """[rsmod BankSettingsScript.kt:39
        onIfModalButton(comps.always_placehold)
            { alwaysPlacehold = !alwaysPlacehold }]

    [clientscript,bankmain_toggleplaceholders_op] has already written
    the varbit — but note the shape: it writes an ABSOLUTE value
    (`%bank_leaveplaceholders = $int2`), which
    [proc,bankmain_toggleplaceholders] picked as the opposite of its
    own copy when it bound the op.  The wire click carries no payload,
    so the server can only flip, and the two stay in step for the same
    reason the note toggle does — both start at 0 after VARP_RESET and
    both change once per click.

    Flipping this to 1 also removes "Placeholder" from the grid menu
    (the item-op script gates cc_setop(10, ...) on the varbit being 0),
    which the client does off its own copy without a rebuild.
    """
    if op != 1:
        return
    current = session.varps.get_varbit(VARBIT_LEAVE_PLACEHOLDERS)
    session.varps.set_varbit(VARBIT_LEAVE_PLACEHOLDERS,
                             0 if current else 1)


def _release_placeholders(session, server, confirmed):
    """[rsmod BankInvScript.removePlaceholders — the no-tab overload]

    Silent when nothing was removed, per rsmod: only the per-tab
    overload carries "You don't have any placeholders to release.",
    and the whole-bank path is already guarded by the caller.
    """
    if not confirmed:
        return
    bank = get_inv(session, INV_BANK)
    if bank_storage.remove_all_placeholders(server, bank):
        inv_send(session, bank)


def _on_release_placeholders(session, server, op):
    """[rsmod BankSettingsScript.selectReleasePlaceholders ->
        BankInvScript.releasePlaceholders]

    The client greys the button and rebinds its op to a bare
    opsound when it counts no placeholders (bankmenu_releaseplaceholders_draw,
    1272), but the component's transmitop is static, so the click still arrives.
    The containsPlaceholder guard is rsmod's and is what makes that
    click a no-op rather than an empty confirmation prompt.

    rsmod plays synths.paper_turn after a successful removal.  That
    synth has no entry in symbols/synth.sym in this dump, so it is
    omitted rather than guessed; bankmenu_releaseplaceholders_op (1273) already
    plays interface_select1 on the click.
    """
    if op != 1:
        return
    bank = get_inv(session, INV_BANK)
    if not any(s is not None and bank_item_forms.is_placeholder(server, s[0])
               for s in bank):
        return
    confirm_overlay(
        session, COMP_POPUP,
        "Release all placeholders?",
        "This option will release <col=ffb83f>all</col> the "
        "placeholders throughout your <col=ffb83f>whole bank</col>."
        "<br><br>Are you sure?",
        "<col=ff0000>Cancel</col>",
        "<col=0dc10d>Release them all</col>",
        lambda ok, _s=session, _sv=server:
            _release_placeholders(_s, _sv, ok))


def register_handlers(bus, server):
    """Register the two static Op1 controls in the existing startup order."""
    on_if_button_id(bus, IFACE_BANKMAIN, COMP_PLACEHOLDER_TOGGLE,
                    lambda session, op=1, **_:
                        _on_placeholder_toggle(session, op))
    on_if_button_id(bus, IFACE_BANKMAIN, COMP_RELEASE_PLACEHOLDERS,
                    lambda session, op=1, _s=server, **_:
                        _on_release_placeholders(session, _s, op))
