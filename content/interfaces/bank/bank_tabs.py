"""Personal bank tab controls, view mirrors, and dynamic tab grants.

Ownership reference: TSPS main 189997cfebbc4fb77bbbb58ede30253942d258b1,
Bank.ts handleWidgetAction (TABS_CHILD / SEARCH_CHILD) -> viewTab /
collapseTab / releasePlaceholders. Preserve Python_RS's packed-bank
storage API, existing view mirrors and rev243 dynamic grants. Search
remains client-owned; this does not introduce server-side filtering.
"""

import logging

from api.bank import bank_storage
from api.bank.bank_storage import TAB_ALL, TAB_LAST, VARBIT_CURRENT_TAB
from api.config import refs
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import if_set_events, mes
from api.script.script_dsl import on_if_button_id
from engine.game.inv import INV_BANK, get_inv, inv_send
from .bank_controls import _ops

logger = logging.getLogger("rsprox.content.bank")

IFACE_BANKMAIN = refs.interfaces.bankmain
COMP_BANK_TABS = refs.components.bankmain_tabs
COMP_BANK_ITEMS = refs.components.bankmain_items

# [proc,bankmain_tabicon]: cc_create(tabs, ..., calc($tab + 9 + 1)).
# Tab 0 -> sub 10, tabs 1-9 -> subs 11..19.
TAB_MAIN = 10
TAB_OTHER_FIRST = 11
TAB_OTHER_LAST = 19

# rsmod bank_comsubs.tab_extended_slots_offset, offset by
# bank.indices.last: the subs the client sends when an obj is dropped
# just past a tab's last item.  Offset 19 is the main tab, 20..28 are
# tabs 1..9 — rsmod reads it as forIndex(tabIndex - 1) ?: Main.
EXT_TAB_OFFSET_FIRST = 19
EXT_TAB_OFFSET_LAST = 28

# bankmain:search — transmitop=1, op1=Search in rev243 bankmain.if3.
# The search itself is entirely client-side: the filter lives in varcs
# (meslayermode 5, meslayerinput 359) that never cross the wire, and
# bankmain_build does the filtering.  All the server owns is the
# %bank_currenttab reset below.
COMP_SEARCH = refs.components.bankmain_search.child

# Tab 0: cc_setop(1,"View all items") + cc_setop(7,"Remove
# placeholders") — both confirmed in [proc,bankmain_tabicon].
_MASK_TAB_MAIN = _ops(1, 7) | IfEvent.DragTarget

# Tabs 1-9: VERIFIED.  [proc,bankmain_tabicon] delegates the numbered
# tabs to [proc,bankmain_tabicon_setcommonops] (507), which opens with
#     cc_setop(1, "View tab");
#     cc_setop(6, "Collapse tab");
#     cc_setop(7, "Remove placeholders");
# — exactly rsmod's mask. Keep both tab op grants.
_MASK_TAB_OTHER = _ops(1, 6, 7) | IfEvent.Depth1 | IfEvent.DragTarget


def grant_events(session, bank):
    """Grant tab icons and extended targets in the original open order."""
    if_set_events(session, COMP_BANK_TABS,
                  TAB_MAIN, TAB_MAIN, _MASK_TAB_MAIN)
    if_set_events(session, COMP_BANK_TABS,
                  TAB_OTHER_FIRST, TAB_OTHER_LAST, _MASK_TAB_OTHER)

    # Extended tab slots — the subs the client sends when an obj is
    # dropped just past a tab's last item.  rsmod grants exactly this
    # range as DragTarget (BankOpenScript.kt:107-109).  The container
    # really does allocate that far: [proc,bankmain_build] hides
    # children up to calc(1410 + 9 * 3) = 1437.
    if_set_events(session, COMP_BANK_ITEMS,
                  bank.size - 1 + EXT_TAB_OFFSET_FIRST,
                  bank.size - 1 + EXT_TAB_OFFSET_LAST,
                  IfEvent.DragTarget)


def _on_search_toggle(session, op):
    """[clientscript,bankmain_search_toggle]

    Everything the search does is client-side — ~meslayer_mode11 opens
    the input, bankmain_build applies the filter, and both the string
    and the mode are varcs the server cannot see.  One line of that
    script is ours:

        %bank_currenttab = 0;

    It sits ABOVE the open/close branch, so toggling search either way
    drops the view to "view all".  bank_storage.bank_place reads the mirrored
    varbit to choose a deposit's tab, so without this the server keeps
    filling a tab the player has stopped looking at.

    The bank-tags refusal returns before that line, so a refused
    toggle must not reset the tab.  We never reach it —
    %banktags_active_tag is a varc, bank tags are unimplemented, and
    it reads -1 — but the ordering is the client's and is kept rather
    than flattened.
    """
    if op != 1:
        return
    session.varps.set_varbit(VARBIT_CURRENT_TAB, TAB_ALL)


def _on_tab_op(session, server, op, sub):
    """[rsmod BankInvScript.selectTab]

    [proc,bankmain_tabicon] creates the icons at calc($tab + 9 + 1),
    so the tab number is comsub - TAB_MAIN: sub 10 is the main icon
    (tab 0) and subs 11..19 are tabs 1..9.  rsmod computes the same
    thing as `comsub - other_tabs.first` with a null-to-Main fallback.

    The view operation is Op1. [clientscript,bankmain_switchtab] returns immediately
    unless op is 1, and has ALREADY written %bank_currenttab and
    rebuilt the panel.  This mirrors it — but unlike the note toggle,
    the value is carried by the click rather than flipped blind, so
    the two cannot drift.
    """
    tab = sub - TAB_MAIN
    if not TAB_ALL <= tab <= TAB_LAST:
        return

    bank = get_inv(session, INV_BANK)

    if op == 7:                       # Remove placeholders
        # rsmod selectTab routes Op7 for the main icon and the
        # numbered tabs alike, so this sits above the empty-tab guard
        # — the main tab is never "empty" in the guard's sense.
        if not bank_storage.remove_tab_placeholders(session, server, bank, tab):
            mes(session, "You don't have any placeholders to release.")
            return
        inv_send(session, bank)
        return

    if tab == TAB_ALL:
        if op == 1:
            session.varps.set_varbit(VARBIT_CURRENT_TAB, TAB_ALL)
        return

    if op == 6:                       # Collapse tab
        if bank_storage.tab_size(session, tab) == 0:
            return
        bank_storage.collapse_tab(session, bank, tab)
        inv_send(session, bank)
        return

    if op != 1:
        logger.info(f"[{session.username}] bank: unhandled tab op "
                    f"{op} on tab {tab}")
        return

    if tab != TAB_ALL and bank_storage.tab_size(session, tab) == 0:
        # rsmod's guard.  Not reachable from the rev243 client: an
        # empty tab is drawn as the "New tab" slot, whose op1 is bound
        # to opsound and never reaches us.
        mes(session, "To create a new tab, drag items from your bank "
                     "onto this tab.")
        return
    session.varps.set_varbit(VARBIT_CURRENT_TAB, tab)


def register_handlers(bus, server):
    """Register the tab icon button before the drag handlers."""
    on_if_button_id(bus, IFACE_BANKMAIN, COMP_BANK_TABS[1],
                    lambda session, op=1, sub=-1, _s=server, **_:
                        _on_tab_op(session, _s, op, sub))


def register_search_handler(bus):
    """Register the client-owned search mirror at its existing position."""
    on_if_button_id(bus, IFACE_BANKMAIN, COMP_SEARCH,
                    lambda session, op=1, **_:
                        _on_search_toggle(session, op))
