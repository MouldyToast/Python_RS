"""Bank filler buttons, clear operations and their confirmation lifecycle.

Ownership/compaction reference: TSPS main b9ea0be9653465998bfb5453b20dd53dfce81da0,
server/plugins/interface/BankSettings.plugin.js (menuClick -> menuButton ->
fill -> addFillers/askFillerAmount; Bank.ts ITEM_OP_EVENT -> fillerOp).
Keep Python_RS's packed bank, confirmation, and pre-withdrawal dispatch;
TSPS uses separate tab containers and may retain gaps until reopen.
In rev243, bankmain_drawitem labels filler ops 7 and 8 Clear and Clear-All.
Keep both existing paths, nonzero confirmations, and inventory send order.
"""

from api.bank import bank_storage
from api.bank.bank_storage import TAB_ALL
from api.config import refs
from api.player_output.ui_api import confirm_overlay, count_dialog, mes
from api.script.script_dsl import on_if_button_id
from engine.game.inv import INV_BANK, get_inv, inv_send
from .bank_controls import _ALL, _DIALOG_TITLE

IFACE_BANKMAIN = refs.interfaces.bankmain
COMP_POPUP = refs.components.bankmain_popup

# ── bank fillers ──────────────────────────────────────────────────
# symbols/obj.sym.  dump.obj: stackable=never, cost=0, weight=0g,
# desc="Fills your bank." — one slot each, which is the whole point.
# No certlink or placeholderlink, so bank_item_forms.cert and
# bank_item_forms.placeholder_for already return None for it.
OBJ_BANK_FILLER = 20594

# symbols/varbit.sym; basevar lotr_region, bits 28-31.
# [clientscript,bankmenu_bank_fillers_op] (2210) writes it client-side from
# enum_1907(component -> int), so the server mirrors the value the
# clicked component names rather than flipping.
VARBIT_FILLER_MODE = refs.varbits.bank_fillermode

# enum_1907, verbatim — and identical to rsmod's BankFillerMode
# varValues.  bank_filler_all is absent from the enum and takes its
# default of 0.  All six carry transmitop=1 in bankmain.if3; the
# _text twins carry none, so no click can land on those.
COMP_FILLER_MODES = {
    refs.components.bankmain_bank_filler_1.child: 1,    # bank_filler_1
    refs.components.bankmain_bank_filler_10.child: 2,    # bank_filler_10
    refs.components.bankmain_bank_filler_50.child: 3,    # bank_filler_50
    refs.components.bankmain_bank_filler_x.child: 4,    # bank_filler_x
    refs.components.bankmain_bank_filler_all.child: 0,    # bank_filler_all  (enum default)
}
COMP_FILLER_CONFIRM = refs.components.bankmain_bank_filler_confirm.child      # bankmain:bank_filler_confirm, "Fill"

FILLER_MODE_X = 4
# [rsmod BankFillerMode.toCount] — X prompts instead, and mode 0
# ("All") is deliberately absent: _on_filler_confirm reads this with
# `.get(mode, _ALL)`, so All takes the default and _add_fillers clamps
# it to free space.
_FILLER_COUNTS = {1: 1, 2: 10, 3: 50}

# [proc,bankmain_drawitem] (278) labels these specifically for fillers.
OP_FILLER_REMOVE_ONE = 7       # "Clear"
OP_FILLER_REMOVE_ALL = 8       # "Clear-All"


def _is_filler(obj_id):
    """[rsmod ObjType.isType(bank_objs.filler)] — an id compare."""
    return obj_id == OBJ_BANK_FILLER


def _add_fillers(session, server, count):
    """[rsmod BankInvScript.addBankFillers]

    Fillers always go to the MAIN tab, never the selected one —
    rsmod hardcodes `targetTab = BankTab.Main`.  They fill empty slots
    from the main tab's start up to the capacity, so on a densely
    packed bank that is the run immediately after the last item.

    rsmod builds them as InvObj(filler, vars = 1) so later
    transactions cannot merge them.  Nothing here merges a slot it did
    not place — the bank's always-stack rule only applies through
    bank_storage.bank_place, which fillers never reach — so they are stored as an
    ordinary (obj, 1).
    """
    bank = get_inv(session, INV_BANK)
    capacity = bank_storage.bank_capacity(session)
    free = capacity - bank.occupied_space()
    if free <= 0:
        mes(session, "Your bank is already full, so there is no "
                     "reason to add any bank fillers.")
        return

    count = min(free, max(0, int(count)))
    if count == 0:
        return

    start, _end = bank_storage.tab_range(session, bank, TAB_ALL)
    added = 0
    for slot in range(start, min(capacity, bank.size)):
        if added >= count:
            break
        if bank[slot] is None:
            bank[slot] = (OBJ_BANK_FILLER, 1)
            added += 1

    if added == 0:
        mes(session, "Your bank is already full, so there is no "
                     "reason to add any bank fillers.")
        return
    mes(session, f"You add {added} bank "
                 f"{'filler' if added == 1 else 'fillers'} to your bank.")
    inv_send(session, bank)


def _clear_fillers(session, server, confirmed):
    """[rsmod BankInvScript.removeFillers, past the confirmation]"""
    if not confirmed:
        return
    bank = get_inv(session, INV_BANK)
    tabs = set()
    for slot in range(bank.size):
        entry = bank[slot]
        if entry is not None and _is_filler(entry[0]):
            tabs.add(bank_storage.tab_of_slot(session, bank, slot))
            bank[slot] = None
    if not tabs:
        return
    # Keep the existing ascending trim order, with the main tab last.
    # trim_tab closes the slots and, if a numbered tab empties, renumbers
    # every later tab. Translate each original affected tab number just
    # before trimming it. Otherwise an emptied lower tab leaves gaps in
    # the later affected tab that took its number.
    #
    # TSPS BankSettings.clearFillers -> Bank.refreshItems -> reconfigureTabs
    # works with individual tab containers. Python_RS uses a packed bank,
    # so it must also close gaps within the affected tabs.
    removed_tabs = 0
    for original_tab in sorted(tabs, key=lambda t: (t == TAB_ALL, t)):
        tab = original_tab - removed_tabs if original_tab != TAB_ALL else TAB_ALL
        size = bank_storage.tab_size(session, tab)
        gaps = bank_storage.trim_tab(session, bank, tab)
        if tab != TAB_ALL and size > 0 and gaps == size:
            removed_tabs += 1
    inv_send(session, bank)


def _on_remove_fillers(session, server):
    """[rsmod BankInvScript.removeFillers] — the confirmation half."""
    confirm_overlay(
        session, COMP_POPUP,
        "Clear all fillers?",
        "This option will clear <col=ffb83f>all</col> the bank "
        "fillers throughout your <col=ffb83f>whole bank</col>."
        "<br><br>Are you sure?",
        "<col=ff0000>Cancel</col>",
        "<col=0dc10d>Clear them all</col>",
        lambda ok, _s=session, _sv=server: _clear_fillers(_s, _sv, ok))


def _on_filler_mode(session, mode, op):
    """[rsmod BankSettingsScript bank_fillers_1 .. _all]

    [clientscript,bankmenu_bank_fillers_op] has already written %bank_fillermode
    from enum_1907 and redrawn the five buttons.  The mode is decided
    by WHICH component was clicked, so the server writes the same
    absolute value rather than flipping — no drift, unlike the note
    toggle.
    """
    if op != 1:
        return
    session.varps.set_varbit(VARBIT_FILLER_MODE, mode)


def _on_filler_confirm(session, server, op):
    """[rsmod BankSettingsScript.selectBankFillerFill]

    [clientscript,bankmenu_bank_filler_confirm_op] plays a sound and
    nothing else, so every part of this is ours. X prompts; the other four
    are fixed, with
    "All" as _ALL for _add_fillers to clamp against free space.
    """
    if op != 1:
        return
    mode = session.varps.get_varbit(VARBIT_FILLER_MODE)
    if mode == FILLER_MODE_X:
        count_dialog(session, _DIALOG_TITLE,
                     lambda n, _s=session, _sv=server:
                         _add_fillers(_s, _sv, n))
        return
    _add_fillers(session, server, _FILLER_COUNTS.get(mode, _ALL))


def on_item_op(session, server, bank, op, sub):
    """Handle an already identified filler before ordinary withdrawals."""
    if op == OP_FILLER_REMOVE_ONE:          # "Clear"
        bank[sub] = None
        bank_storage.bank_slot_freed(session, bank, sub)
        inv_send(session, bank)
    elif op == OP_FILLER_REMOVE_ALL:        # "Clear-All"
        _on_remove_fillers(session, server)


def register_handlers(bus, server):
    """Register the six filler controls at the original bank startup position."""
    # Bank fillers.  All six carry transmitop=1 in bankmain.if3 — no
    # grants.  The mode is bound per component, matching
    # enum_1907, so no comsub is involved.
    for _child, _mode in COMP_FILLER_MODES.items():
        on_if_button_id(bus, IFACE_BANKMAIN, _child,
                        lambda session, op=1, _m=_mode, **_:
                            _on_filler_mode(session, _m, op))
    on_if_button_id(bus, IFACE_BANKMAIN, COMP_FILLER_CONFIRM,
                    lambda session, op=1, _s=server, **_:
                        _on_filler_confirm(session, _s, op))
