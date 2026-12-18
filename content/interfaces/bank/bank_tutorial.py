import logging

from api.config import refs
from api.player_output.dialogs import register_pausebutton_handler
from api.player_output.interfaces import IfEvent, pack_combined
from api.player_output.output import _flush_varps
from api.player_output.ui_api import (
    close_modals, if_close_sub, if_open_main_side_pair, if_open_overlay,
    if_set_events, run_client_script,
)
from api.script.script_dsl import on_modal_button, on_overlay_button
from .bank_controls import BANK_MODAL

logger = logging.getLogger("rsprox.content.bank")

IFACE_BANKMAIN = refs.interfaces.bankmain
IFACE_BANKSIDE = refs.interfaces.bankside

COMP_BANK_TUT = refs.components.bankmain_bank_tut.child               # bankmain:bank_tut            events=2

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


def _tutorial_show_page(session, index):
    (text, off_x, off_y, off_h, off_w,
     pos_h, pos_v, hide_box) = _TUTORIAL_PAGES[index]
    session.bank_tutorial_page = index
    session.varps.set_varbit(VARBIT_HINT_STEP, index)

    _flush_varps(session)

    run_client_script(session, CS2_HIGHLIGHT_SCREEN,
                      pack_combined(*COMP_BANK_HIGHLIGHT),
                      off_x, off_y, off_h, off_w, pos_h, pos_v,
                      TUTORIAL_TRANSPARENCY, hide_box)
    run_client_script(session, CS2_HIGHLIGHT_TEXTBOX, text, -1,
                      1 if index == len(_TUTORIAL_PAGES) - 1 else 0,
                      1, pack_combined(*COMP_BANK_HIGHLIGHT))


def _start_bank_tutorial(session, op):
    if session.ui.contains_overlay(IFACE_SCREENHIGHLIGHT):
        return
    close_modals(session)
    if_open_main_side_pair(session, IFACE_BANKMAIN, IFACE_BANKSIDE, colour=-1, transparency=-2)
    session.varps.set_varbit(VARBIT_HINT_MAX_STEP, len(_TUTORIAL_PAGES))

    run_client_script(session, CS2_HIGHLIGHT_NOCLICK,
                      pack_combined(*COMP_SIDE_HIGHLIGHT))
    if_open_overlay(session, IFACE_SCREENHIGHLIGHT, COMP_BANK_HIGHLIGHT)
    for _comp in (COMP_HIGHLIGHT_NEXT, COMP_HIGHLIGHT_PREV):
        if_set_events(session, _comp, HIGHLIGHT_BUTTON_SUB,
                      HIGHLIGHT_BUTTON_SUB, IfEvent.Op1)
    run_client_script(session, CS2_HIGHLIGHT_START,
                      pack_combined(*COMP_BANK_HIGHLIGHT))
    _tutorial_show_page(session, 0)
    if_set_events(session, COMP_HIGHLIGHT_PAUSE, -1, -1,
                  IfEvent.PauseButton)
    logger.info(f"[{session.username}] bank tutorial started "
                f"({len(_TUTORIAL_PAGES)} pages)")


def _on_tutorial_page_button(session, delta):
    index = getattr(session, "bank_tutorial_page", None)
    if index is None:
        return
    target = index + delta
    if not 0 <= target < len(_TUTORIAL_PAGES):
        target = index
    _tutorial_show_page(session, target)


def _end_bank_tutorial(session, server, open_bank):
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
    _flush_varps(session)


def on_bank_closed(session):
    session.bank_tutorial_page = None


def register_open_handler(bus):
    on_modal_button(bus, (IFACE_BANKMAIN, COMP_BANK_TUT), BANK_MODAL, _start_bank_tutorial)


def register_overlay_handlers(bus, server, open_bank):
    on_overlay_button(bus, COMP_HIGHLIGHT_NEXT,
                      lambda session, sub: _on_tutorial_page_button(session, 1), dynamic=True)
    on_overlay_button(bus, COMP_HIGHLIGHT_PREV,
                      lambda session, sub: _on_tutorial_page_button(session, -1), dynamic=True)

    def finish(session, child, sub):
        if (child == COMP_HIGHLIGHT_PAUSE[1] and session.ui.contains_overlay(IFACE_SCREENHIGHLIGHT)
                and session.ui.has_event(*COMP_HIGHLIGHT_PAUSE, sub, IfEvent.PauseButton)):
            _end_bank_tutorial(session, server, open_bank)

    register_pausebutton_handler(IFACE_SCREENHIGHLIGHT, finish)
