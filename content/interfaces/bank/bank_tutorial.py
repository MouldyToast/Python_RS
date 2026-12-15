"""Bank tutorial and its screenhighlight (664) lifecycle.

Ownership reference: TSPS main 5e135c45dad4139eecf0931bdb8ed8fcf6b91bbc,
server/plugins/interface/BankTutorial.plugin.js -> ScreenHighlight.plugin.js.
This is an extraction of Python_RS's existing bank-only implementation,
not a port of TSPS's separate generic highlight controller, 16-step data,
or temporary swap-mode override. Keep the 13 pages, varp/CS2 order, guards,
pausebutton lifecycle, and ordinary bank reopen behavior unchanged.
"""

import logging

from api.config import refs
from api.player_output.dialogs import register_pausebutton_handler
from api.player_output.interfaces import IfEvent, pack_combined
from api.player_output.output import _flush_varps
from api.player_output.ui_api import (
    close_modals, if_close_sub, if_open_main_side_pair, if_open_overlay,
    if_set_events, run_client_script,
)
from api.script.script_dsl import on_if_button_id
from .bank_controls import _ops

logger = logging.getLogger("rsprox.content.bank")

IFACE_BANKMAIN = refs.interfaces.bankmain
IFACE_BANKSIDE = refs.interfaces.bankside

COMP_BANK_TUT = refs.components.bankmain_bank_tut.child               # bankmain:bank_tut            events=2

# ── bank tutorial ─────────────────────────────────────────────────
# [rsmod content/interfaces/bank/scripts/BankTutorialScript.kt]
#
# The client's own 12:4 handler, [clientscript,script3375], is a
# sound plus if_setop(1, "") plus if_setonop(null).  It opens nothing.
IFACE_SCREENHIGHLIGHT = refs.interfaces.screenhighlight         # symbols/interface.sym
COMP_HIGHLIGHT_PAUSE = refs.components.screenhighlight_pausebutton     # screenhighlight:pausebutton
COMP_HIGHLIGHT_NEXT = refs.components.screenhighlight_continue     # screenhighlight:continue
COMP_HIGHLIGHT_PREV = refs.components.screenhighlight_previous     # screenhighlight:previous
COMP_BANK_HIGHLIGHT = refs.components.bankmain_bank_highlight     # bankmain:bank_highlight
COMP_SIDE_HIGHLIGHT = refs.components.bankside_bankside_highlight      # bankside:bankside_highlight

# [proc,highlight_button] builds each page button with
# ~v2_stone_button_filled, which cc_creates subs 0..8 and RETURNS 9 —
# so the clickable text lands on sub 9 and nothing else on the
# component is clickable.  rsmod grants exactly 9..9.
HIGHLIGHT_BUTTON_SUB = 9

CS2_HIGHLIGHT_NOCLICK = refs.client_scripts.highlight_noclick        # highlight_noclick(component)
CS2_HIGHLIGHT_NOCLICK_CLEAR = refs.client_scripts.highlight_noclick_clear  # highlight_noclick_clear(component)
CS2_HIGHLIGHT_START = refs.client_scripts.highlight_start          # highlight_start(component)
CS2_HIGHLIGHT_SCREEN = refs.client_scripts.highlight_screen         # highlight_screen(...)
CS2_HIGHLIGHT_HIDE_LAYER = refs.client_scripts.highlight_screen_hide_layer     # highlight_screen_hide_layer(com)
CS2_HIGHLIGHT_TEXTBOX = refs.client_scripts.highlight_textbox        # highlight_textbox(...)

# rsmod tutorial_current_page / tutorial_total_pages.  BOTH client
# scripts read them: [proc,highlight_textbox] draws the "n/N" counter
# with if_settext("<tostring(calc(1 + %hnt_hint_step))>/..."), and
# [clientscript,highlight_textbox] picks Continue vs Finish and greys
# Previous on page 0.  See _tutorial_show_page for why that forces a
# flush.
VARBIT_HINT_STEP = refs.varbits.hnt_hint_step            # hnt_hint_step
VARBIT_HINT_MAX_STEP = refs.varbits.hnt_hint_max_step        # hnt_hint_max_step

# ^setpos_abs_* — rsmod api/config/Constants.kt:108-112.
SETPOS_ABS_TOP = 0
SETPOS_ABS_LEFT = 0
SETPOS_ABS_BOTTOM = 2
SETPOS_ABS_RIGHT = 2

# rsmod's Page.transparency is 100 on all thirteen pages, so it is a
# constant here rather than a fourteenth column of the same number.
TUTORIAL_TRANSPARENCY = 100

# [rsmod BankTutorialScript.pages].  Columns are CS2 3409's arguments
# after the target component, minus transparency:
#
#   (text, offX, offY, offH, offW, setposh, setposv, hide_box)
#
# hide_box is rsmod's hideCom7 — [proc,highlight_screen]'s last
# argument, which if_sethides screenhighlight:background (664:7), the
# highlight rectangle itself.  True means "dim everything, point at
# nothing".
#
# TWO DIVERGENCES FROM RSMOD, both in the text only:
#   - rsmod's strings are .trimIndent() blocks, so each continuation
#     line carries a literal newline plus the leading space that was
#     meant to be the word separator.  Collapsed to one line here.
#     [proc,script3416] measures with `paraheight`, i.e. the client
#     word-wraps, so the newlines were never load-bearing.
#   - page 7 closes two <col> tags with <col=ffffff> in rsmod.  Fixed.
#     These strings are rsmod's own authoring, not cache data — the
#     file's own comment says "Consider moving these to cache" — so
#     there is no cache entry to defer to.
_TUTORIAL_PAGES = (
    ("This is your bank. No one else can touch it but you.",
     0, 0, 0, 0, SETPOS_ABS_RIGHT, SETPOS_ABS_BOTTOM, 1),
    ("The bank is used to <col=ffffff>store</col> your items. You can "
     "click on an item in your inventory to <col=ffffff>move it into "
     "your bank</col>.",
     0, 0, 0, 0, SETPOS_ABS_RIGHT, SETPOS_ABS_BOTTOM, 1),
    ("If you want to move <col=ffffff>everything</col> from your "
     "<col=ffffff>inventory</col> into the bank, you can use the "
     "<col=ffffff>deposit all button</col>.",
     44, 44, 39, 2, SETPOS_ABS_RIGHT, SETPOS_ABS_BOTTOM, 0),
    ("This is the <col=ffffff>deposit worn button</col> that will move "
     "<col=ffffff>all</col> your <col=ffffff>worn</col> items into the "
     "bank for you.",
     44, 44, 2, 2, SETPOS_ABS_RIGHT, SETPOS_ABS_BOTTOM, 0),
    ("If you want to deposit or withdraw <col=ffffff>more than one "
     "item</col>, you can <col=ffffff>right-click</col> on the item "
     "and select a <col=ffffff>quantity</col> of the item to withdraw.",
     0, 0, 0, 0, SETPOS_ABS_RIGHT, SETPOS_ABS_BOTTOM, 1),
    ("You can also <col=ffffff>change the amount</col> of items moved "
     "by changing the <col=ffffff>quantity buttons</col>.",
     130, 40, 203, 2, SETPOS_ABS_LEFT, SETPOS_ABS_BOTTOM, 0),
    ("You can also withdraw items as <col=ffffff>bank notes</col>. You "
     "withdraw an item as a bank note by changing the <col=ffffff>"
     "withdraw option to note</col>. Items that <col=ffffff>stack and "
     "untradable items can't be withdrawn as bank notes</col>.",
     105, 40, 102, 2, SETPOS_ABS_LEFT, SETPOS_ABS_BOTTOM, 0),
    ("<col=ffffff>Bank notes</col> are useful when you need to "
     "<col=ffffff>transfer a large amount of goods</col> around the "
     "game. You are able to sell them using the Grand Exchange, to "
     "stores and to other players. <col=ffffff>To turn them back into "
     "items, deposit them into the bank and withdraw them as an "
     "item</col>.",
     105, 40, 102, 2, SETPOS_ABS_LEFT, SETPOS_ABS_BOTTOM, 0),
    ("You can drag items around the bank to move them. There are "
     "<col=ffffff>two types of item movement</col>, swap and insert. "
     "If you have <col=ffffff>swap</col> selected, when you "
     "<col=ffffff>drag an item onto another</col> in the bank then the "
     "<col=ffffff>items will swap position</col> with each other.",
     105, 40, 102, 2, SETPOS_ABS_LEFT, SETPOS_ABS_BOTTOM, 0),
    ("Here you can <col=ffffff>create or manage your bank tabs</col>. "
     "If you have space, there will be a <col=ffffff>tab with a + "
     "icon</col> on it. You can <col=ffffff>drag an item onto it to "
     "create a bank tab</col>. You can <col=ffffff>right-click on a "
     "tab </col>and select <col=ffffff>'Collapse tab'</col> to remove "
     "the tab and <col=ffffff>move the items</col> in the tab "
     "<col=ffffff>to the main bank tab</col>. You can have a maximum "
     "of 9 custom tabs.",
     409, 46, 40, 32, SETPOS_ABS_LEFT, SETPOS_ABS_TOP, 0),
    ("If you want to <col=ffffff>stop items moving around your "
     "bank</col> when you withdraw an item, you can <col=ffffff>create "
     "a placeholder</col> to keep an unusable copy in your bank. "
     "Simply<col=ffffff> right-click on an item</col> in the bank and "
     "<col=ffffff>click on the placeholder option</col>. "
     "Alternatively, you can <col=ffffff>toggle</col> on the "
     "<col=ffffff>placeholder button</col> to <col=ffffff>"
     "automatically create a placeholder</col> when withdrawing an "
     "item.",
     409, 46, 40, 32, SETPOS_ABS_LEFT, SETPOS_ABS_TOP, 0),
    ("You can <col=ffffff>equip items</col> while the <col=ffffff>bank "
     "is open</col>. To do this,<col=ffffff> withdraw the armour and "
     "weapons</col> you want, then <col=ffffff>right-click the item "
     "and click the wear option</col>. You can also <col=ffffff>eat "
     "and drink</col> items in your inventory while the <col=ffffff>"
     "bank is open</col> too, by <col=ffffff>selecting the eat or "
     "drink option</col> instead.",
     0, 0, 0, 0, SETPOS_ABS_RIGHT, SETPOS_ABS_BOTTOM, 1),
    ("Alternatively, you can access the <col=ffffff>equipment "
     "tab</col> here and equip items in your inventory by "
     "<col=ffffff>left-clicking instead</col>.",
     30, 30, 10, 40, SETPOS_ABS_LEFT, SETPOS_ABS_TOP, 0),
)

# ── bank tutorial ─────────────────────────────────────────────────

def _open_bank_no_events(session):
    """[rsmod Player.openBankWithoutEvents]

    rsmod sets disableIfEvents around ifOpenMainSidePair; here the
    grants are an explicit call in open_bank, so "without events" is
    just the pair on its own.  Same (-1, -2) as open_bank — see bank.py for why the transparency is not cosmetic.

    Re-opening is what makes the bank inert for the tutorial's
    duration: IF_OPENSUB reinitialises the interface and drops the
    previous open's IF_SETEVENTS grants.
    """
    if_open_main_side_pair(session, IFACE_BANKMAIN, IFACE_BANKSIDE,
                           colour=-1, transparency=-2)


def _tutorial_show_page(session, index):
    """[rsmod BankTutorialScript.showPage]"""
    (text, off_x, off_y, off_h, off_w,
     pos_h, pos_v, hide_box) = _TUTORIAL_PAGES[index]
    session.bank_tutorial_page = index
    session.varps.set_varbit(VARBIT_HINT_STEP, index)

    # THE FLUSH IS LOAD-BEARING.  set_varbit only marks the varp dirty
    # (varbits.py:199-201); the send is a tick away
    # (player_main_process.py:46) or, on a button click, AFTER the
    # handler returns (player_input_process.py:265-268) — while
    # run_client_script writes straight to the socket via _send_now.
    # Without this, the client runs 3413 against the PREVIOUS page's
    # numbers, and BOTH consumers are wrong: [proc,highlight_textbox]
    # draws "n/N" from %hnt_hint_step and %hnt_hint_max_step, and
    # [clientscript,highlight_textbox] reads the same two to choose
    # Continue vs Finish and to grey Previous on page 0.
    _flush_varps(session)

    run_client_script(session, CS2_HIGHLIGHT_SCREEN,
                      pack_combined(*COMP_BANK_HIGHLIGHT),
                      off_x, off_y, off_h, off_w, pos_h, pos_v,
                      TUTORIAL_TRANSPARENCY, hide_box)
    # rsmod's colour = -1 and showCom29 = true.  The third argument is
    # isLastPage, which [clientscript,highlight_textbox] passes on as
    # ~highlight_button's $boolean — it is what makes Finish resume the
    # pausebutton instead of sending another Op1.  The fourth shows
    # screenhighlight:close (664:29), the X.
    run_client_script(session, CS2_HIGHLIGHT_TEXTBOX, text, -1,
                      1 if index == len(_TUTORIAL_PAGES) - 1 else 0,
                      1, pack_combined(*COMP_BANK_HIGHLIGHT))


def _start_bank_tutorial(session, server, op):
    """Op1 on 12:4 bank_tut.
    [rsmod BankTutorialScript.selectTutorial + begin]

    Order is rsmod's exactly: noclick, overlay, page-button grants,
    highlight_start, page 0, pausebutton grant.  The two page-button
    grants land before [proc,highlight_button] has cc_created sub 9 —
    that is fine and is what rsmod does, because IF_SETEVENTS stores a
    range against the component rather than against existing children.

    rsmod's begin() ends in pauseButton(), a suspension.  There are no
    coroutines here, so the tail (ifClose + openBank) moves into
    _end_bank_tutorial, which the RESUME_PAUSEBUTTON handler calls.
    """
    if op != 1:
        return
    if getattr(session, "bank_tutorial_page", None) is not None:
        return

    close_modals(session)
    _open_bank_no_events(session)
    session.bank_tutorial_page = 0
    session.varps.set_varbit(VARBIT_HINT_MAX_STEP, len(_TUTORIAL_PAGES))

    run_client_script(session, CS2_HIGHLIGHT_NOCLICK,
                      pack_combined(*COMP_SIDE_HIGHLIGHT))
    if_open_overlay(session, IFACE_SCREENHIGHLIGHT, COMP_BANK_HIGHLIGHT)
    for _comp in (COMP_HIGHLIGHT_NEXT, COMP_HIGHLIGHT_PREV):
        if_set_events(session, _comp, HIGHLIGHT_BUTTON_SUB,
                      HIGHLIGHT_BUTTON_SUB, _ops(1))
    run_client_script(session, CS2_HIGHLIGHT_START,
                      pack_combined(*COMP_BANK_HIGHLIGHT))
    _tutorial_show_page(session, 0)
    # rsmod ifSetEvents(tutorial_close_button, -1..-1, PauseButton) —
    # the name is misleading, the component is 664:9 pausebutton, not
    # 664:29 close.  -1..-1 is the whole-component range.
    if_set_events(session, COMP_HIGHLIGHT_PAUSE, -1, -1,
                  IfEvent.PauseButton)
    logger.info(f"[{session.username}] bank tutorial started "
                f"({len(_TUTORIAL_PAGES)} pages)")


def _on_tutorial_page_button(session, delta):
    """Op1 sub 9 on 664:31 continue / 664:32 previous.
    [rsmod BankTutorialScript.nextPage / previousPage]

    An out-of-range step REDRAWS the current page rather than being
    ignored, which is rsmod's `showPage(tutorialPage)` fallback and is
    not cosmetic: [clientscript,highlight_next] has already run
    cc_setonop(null) and cc_setop(1, "") on the button it was clicked
    from, so the button is dead client-side until 3413 rebuilds it.
    Ignoring the click would strand it.
    """
    index = getattr(session, "bank_tutorial_page", None)
    if index is None:
        return
    target = index + delta
    if not 0 <= target < len(_TUTORIAL_PAGES):
        target = index
    _tutorial_show_page(session, target)


def _end_bank_tutorial(session, server, open_bank):
    """[rsmod BankTutorialScript.onTutorialClose + selectTutorial tail]

    Reached from RESUME_PAUSEBUTTON on 664:9.  Both client exits land
    there: [clientscript,highlight_next] fires
    if_resume_pausebutton on the last page (Finish), and
    [clientscript,highlight_close_op] fires the same for the X.

    rsmod splits this — onIfClose(tutorial_overlay) does the two clear
    scripts, selectTutorial's tail does ifClose + openBank.  Nothing
    publishes "if_close" for an OVERLAY here (ui_api._note_open_modal
    records modal slots only), so both halves run in one place.

    The two clear scripts act on 12:108 and 15:58, which live inside
    bankmain and bankside — so they must go out BEFORE close_modals
    takes those interfaces down.
    """
    if getattr(session, "bank_tutorial_page", None) is None:
        return
    session.bank_tutorial_page = None
    run_client_script(session, CS2_HIGHLIGHT_HIDE_LAYER,
                      pack_combined(*COMP_BANK_HIGHLIGHT))
    run_client_script(session, CS2_HIGHLIGHT_NOCLICK_CLEAR,
                      pack_combined(*COMP_SIDE_HIGHLIGHT))
    if_close_sub(session, COMP_BANK_HIGHLIGHT, "bank tutorial")
    close_modals(session)
    open_bank(session, server)
    # handle_resume_pausebutton does NOT flush afterwards the way
    # _handle_if_button does (dialogs.py:111-131), and open_bank's
    # bank_storage.compress_bank writes tab sizes.  Flush here or they sit until
    # the next tick and the reopened grid draws pre-compression.
    _flush_varps(session)


def on_bank_closed(session):
    """Drop tutorial state on a real bank close, not on a server reopen."""
    # Esc during the tutorial closes bankmain out from under the
    # overlay and publishes if_close, but nothing resumes the
    # pausebutton — so the page counter would stay live and a later
    # stray Op1 on 664:31 would redraw an overlay whose parent is
    # gone.  Dropping the state is the whole fix; the two clear CS2s
    # are pointless once bankmain has closed.
    #
    # This does NOT fire on the tutorial's own transitions:
    # close_modals sends IF_CLOSESUB and publishes nothing, so only a
    # client-sent CLOSE_MODAL reaches here.
    session.bank_tutorial_page = None


def register_open_handler(bus, server):
    """Register the bank Help button at its original startup position."""
    on_if_button_id(bus, IFACE_BANKMAIN, COMP_BANK_TUT,
                    lambda session, op=1, _s=server, **_:
                        _start_bank_tutorial(session, _s, op))


def register_overlay_handlers(bus, server, open_bank):
    """Register the screenhighlight inputs without importing bank.py."""
    # screenhighlight (664).  Both page buttons are granted Op1 on
    # sub 9 in _start_bank_tutorial — [proc,v2_stone_button_filled]
    # returns 9, so that is the only clickable sub.
    on_if_button_id(bus, IFACE_SCREENHIGHLIGHT,
                    COMP_HIGHLIGHT_NEXT[1],
                    lambda session, op=1, **_:
                        _on_tutorial_page_button(session, 1))
    on_if_button_id(bus, IFACE_SCREENHIGHLIGHT,
                    COMP_HIGHLIGHT_PREV[1],
                    lambda session, op=1, **_:
                        _on_tutorial_page_button(session, -1))
    # Finish and the X both end in if_resume_pausebutton on 664:9,
    # so RESUME_PAUSEBUTTON is the single exit.
    # dialogs.handle_resume_pausebutton calls this POSITIONALLY as
    # handler(session, child, sub) — the three parameters are
    # required, not decorative.
    register_pausebutton_handler(
        IFACE_SCREENHIGHLIGHT,
        lambda session, child, sub, _s=server:
            _end_bank_tutorial(session, _s, open_bank))
