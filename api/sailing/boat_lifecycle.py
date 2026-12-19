from collections.abc import Callable
from dataclasses import dataclass

from api.config.refs import client_scripts, components, interfaces, varbits, varps
from api.player_output.dialogs import register_modal_pausebutton
from api.player_output.interfaces import IfEvent
from api.player_output.output import _flush_varps
from api.player_output.ui_api import (
    MAINMODAL, close_modals, if_close_sub, if_open_main_modal, if_set_events, run_client_script,
)
from api.sailing.cargo import INV_CARGO_HOLD
from api.sailing.dock_definitions import DockDef
from api.sailing.sailing_state import BOAT_SLOT_COUNT
from api.script.script_dsl import modal_open, on_modal_button
from engine.events.event_bus import PluginScript
from engine.game.inv import INV_BANK, get_inv, inv_send, inv_send_stop
from engine.game.player_queue import is_delayed

_INTERFACE = interfaces.sailing_boat_selection
_SLOTS = components.sailing_boat_selection_boats_click_layer
_FRIEND = (_INTERFACE, 8)
_INVENTORIES = (INV_BANK, *INV_CARGO_HOLD.values())
_SELECTION_TYPE = {"board": 3, "shipyard": 2}


@dataclass(frozen=True)
class _Selection:
    dock: DockDef
    server: object
    on_select: Callable
    on_board_friend: Callable | None


def open_boat_selection(session, dock, server, on_select, *, purpose, on_board_friend=None):
    if getattr(session, "open_modal_ifaces", None):
        close_modals(session, session.ui.bus)
    session.varps.set_varbit(varbits.sailing_boat_selection_type, _SELECTION_TYPE[purpose])
    session.varps.set_varp(varps.sailing_boat_selection_current_dock, dock.dbrow)
    _flush_varps(session)
    for inv_id in _INVENTORIES:
        inv_send(session, get_inv(session, inv_id), force_full=True, other=True)

    selection = _Selection(dock, server, on_select, on_board_friend)
    if_open_main_modal(session, _INTERFACE, transparency=-3, data=selection, on_close=_stop_selection)
    run_client_script(session, client_scripts.sailing_boat_selection_init)
    if_set_events(session, _SLOTS, 1, BOAT_SLOT_COUNT, IfEvent.PauseButton | IfEvent.Op1)
    if on_board_friend is not None:
        if_set_events(session, _FRIEND, -1, -1, IfEvent.Op1)


def _stop_selection(session):
    for inv_id in _INVENTORIES:
        inv_send_stop(session, get_inv(session, inv_id))
    session.varps.set_varbit(varbits.sailing_boat_selection_type, 0)
    session.varps.set_varp(varps.sailing_boat_selection_current_dock, -1)
    session.varps.set_varbit(varbits.minimap_state, 2)
    _flush_varps(session)
    run_client_script(session, client_scripts.chatdefault_restoreinput)


def _select(session, child, sub):
    selection = session.main_modal_data
    if child != _SLOTS.child or not 1 <= sub <= BOAT_SLOT_COUNT or not isinstance(selection, _Selection):
        return False
    if_close_sub(session, MAINMODAL)
    selection.on_select(session, selection.dock, sub, selection.server)


def _board_friend(session, op):
    selection = session.main_modal_data
    if not isinstance(selection, _Selection) or selection.on_board_friend is None:
        return False
    if not session.ui.has_event(*_FRIEND, -1, IfEvent.Op1):
        return False
    if_close_sub(session, MAINMODAL)
    selection.on_board_friend(session, selection.dock, selection.server)


class BoatSelectionPlugin(PluginScript):
    def startup(self, bus, server):
        modal = (_INTERFACE,)

        def ready(session):
            return modal_open(session, modal) and not is_delayed(session)

        register_modal_pausebutton(_INTERFACE, _select)
        on_modal_button(bus, _SLOTS, modal, lambda session, op, sub: _select(session, _SLOTS.child, sub),
                        dynamic=True, guard=ready)
        on_modal_button(bus, _FRIEND, modal, _board_friend, guard=ready)
