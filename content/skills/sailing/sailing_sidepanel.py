from functools import partial

from api.config.refs import components
from api.player_output.interfaces import IfEvent
from api.player_output.output import _flush_varps
from api.player_output.ui_api import if_close_sub, if_open_overlay, if_set_events, if_set_hide, run_client_script
from api.script.script_dsl import on_overlay_button

from .sailing_helm import handle_speed_button
from .sailing_defs import (
    IF_COMBAT_INTERFACE, VB_SIDEPANEL_VISIBLE, VB_SIDEPANEL_TABS,
    IF_SIDEPANEL, SLOT_SIDE0, SLOT_STONE0, CS2_SCRIPT8776, CS2_SIDEBUTTON_SWITCH,
    COMP_SIDEPANEL_SWITCH_BUTTON, COMP_SIDEPANEL_FACILITIES_CLICKLAYER,
    COMP_SIDEPANEL_FACILITIES_NPC_TARGET, COMP_SIDEPANEL_CREW_ASSIGN_CLICKLAYER,
    COMP_SIDEPANEL_CREW_ASSIGN_BACK, COMP_SIDEPANEL_CREW_CONTENT_CLICKLAYER,
    COMP_SIDEPANEL_CREW_RADIO_BUTTONS,
)


# Supplemental capture values, not table 166 hotspot counts. The client
# generates action children from fitted parts and their widget descriptors.
_EVENT_END_BY_BOAT = {"raft": 16, "skiff": 40, "sloop": 52}


def set_sidepanel_events(session, boat_type, *, preview=False, include_npc_target=True):
    last_slot = _EVENT_END_BY_BOAT.get(boat_type.key, 16)
    facility_ops = IfEvent.Op1 if preview else IfEvent.Op1 | IfEvent.Op2 | IfEvent.Op3 | IfEvent.Op4
    if_set_events(session, COMP_SIDEPANEL_SWITCH_BUTTON, 11, 11, IfEvent.Op1)
    if_set_events(session, COMP_SIDEPANEL_FACILITIES_CLICKLAYER, 0, last_slot, facility_ops)
    if include_npc_target:
        if_set_events(session, COMP_SIDEPANEL_FACILITIES_NPC_TARGET, 0, last_slot, IfEvent.TgtNpc)
    if_set_events(session, COMP_SIDEPANEL_CREW_ASSIGN_CLICKLAYER, 0, last_slot, IfEvent.Op1)
    if_set_events(session, COMP_SIDEPANEL_CREW_ASSIGN_BACK, 0, 11, IfEvent.Op1)
    if_set_events(session, COMP_SIDEPANEL_CREW_CONTENT_CLICKLAYER, 0, 1, IfEvent.TgtPlayer)
    if_set_events(session, COMP_SIDEPANEL_CREW_RADIO_BUTTONS, 0, 3, IfEvent.Op1)


def open_sidepanel(session, owner=None, *, preview=False):
    owner = session if owner is None else owner
    boat_type = session._shipyard_boat_type if preview else owner.sailing_boat_type
    run_client_script(session, CS2_SCRIPT8776, owner.username or "", 1, "", 1)
    run_client_script(session, CS2_SIDEBUTTON_SWITCH, 0)
    if_open_overlay(session, IF_SIDEPANEL, SLOT_SIDE0)
    if_set_events(session, SLOT_STONE0, -1, -1, IfEvent.Op1)
    set_sidepanel_events(session, boat_type, preview=preview)


def deck_owner(session):
    if getattr(session, "sailing_boat", None) is not None:
        return session
    record = getattr(session, "sailing_guest_boat", None)
    if record is not None and session in record.guests:
        return record.rider_session


def restore_combat_tab(session):
    """TSPS sendTabInterface(0) replaces the panel in the existing tab slot."""
    if_close_sub(session, SLOT_SIDE0)
    if_open_overlay(session, IF_COMBAT_INTERFACE, SLOT_SIDE0)
    if_set_hide(session, components.combat_interface_autocast_defensive, False)
    if_set_hide(session, components.combat_interface_autocast_normal, False)


def switch_to_combat(session, sub):
    if deck_owner(session) is None:
        return
    session.varps.set_varbit(VB_SIDEPANEL_VISIBLE, 0)
    _flush_varps(session)
    restore_combat_tab(session)
    if_set_events(session, SLOT_STONE0, -1, -1, IfEvent.Op1)


def switch_to_sailing(session):
    owner = deck_owner(session)
    if owner is None:
        return
    session.varps.set_varbit(VB_SIDEPANEL_VISIBLE, 1)
    _flush_varps(session)
    open_sidepanel(session, owner)


def click_tab(tab, session):
    session.varps.set_varbit(VB_SIDEPANEL_TABS, tab)


def register_sailing_panel(bus):
    on_overlay_button(bus, COMP_SIDEPANEL_SWITCH_BUTTON, switch_to_combat, dynamic=True)
    on_overlay_button(bus, components.combat_interface_switch_button, switch_to_sailing)
    on_overlay_button(bus, COMP_SIDEPANEL_FACILITIES_CLICKLAYER, handle_speed_button, dynamic=True)
    for tab, child in enumerate((33, 34, 35)):
        on_overlay_button(bus, (IF_SIDEPANEL, child), partial(click_tab, tab))
