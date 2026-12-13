"""Server actions for the sailing sidepanel and its combat-tab switch."""

from functools import partial

from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import SUB_OVERLAY, _open_sub, if_set_events
from api.sailing.sailing_ui_helpers import _flush_varps, _set_varbit
from api.script.script_dsl import on_if_button_id

from .sailing_defs import IF_COMBAT_INTERFACE, IF_SIDEPANEL, SLOT_SIDE0, SLOT_STONE0, VB_SIDEPANEL_TABS, VB_SIDEPANEL_VISIBLE
from .sailing_sidepanel import open_sidepanel


def switch_to_combat(session, op, **_):
    if op != 1 or getattr(session, "sailing_boat", None) is None:
        return
    _set_varbit(session, VB_SIDEPANEL_VISIBLE, 0)
    _flush_varps(session)
    _open_sub(session, IF_COMBAT_INTERFACE, *SLOT_SIDE0, SUB_OVERLAY, "combat_interface")
    if_set_events(session, SLOT_STONE0, -1, -1, IfEvent.Op1)


def switch_to_sailing(session, op, **_):
    if op != 1 or getattr(session, "sailing_boat", None) is None:
        return
    _set_varbit(session, VB_SIDEPANEL_VISIBLE, 1)
    _flush_varps(session)
    open_sidepanel(session)


def click_tab(tab, session, op, **_):
    if op == 1:
        _set_varbit(session, VB_SIDEPANEL_TABS, tab)


def register(bus):
    on_if_button_id(bus, IF_SIDEPANEL, 1, switch_to_combat)
    on_if_button_id(bus, IF_COMBAT_INTERFACE, 48, switch_to_sailing)
    for tab, child in enumerate((33, 34, 35)):
        on_if_button_id(bus, IF_SIDEPANEL, child, partial(click_tab, tab))
