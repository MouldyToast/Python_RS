"""Mount the sailing sidepanel and advertise its native action ranges."""

from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import SUB_OVERLAY, _open_sub, if_set_events, run_client_script

from .sailing_defs import (
    IF_SIDEPANEL, SLOT_SIDE0, SLOT_STONE0, CS2_SCRIPT8776, CS2_SIDEBUTTON_SWITCH,
    COMP_SIDEPANEL_SWITCH_BUTTON, COMP_SIDEPANEL_FACILITIES_CLICKLAYER,
    COMP_SIDEPANEL_FACILITIES_NPC_TARGET, COMP_SIDEPANEL_CREW_ASSIGN_CLICKLAYER,
    COMP_SIDEPANEL_CREW_ASSIGN_BACK, COMP_SIDEPANEL_CREW_CONTENT_CLICKLAYER,
    COMP_SIDEPANEL_CREW_RADIO_BUTTONS,
)


# Supplemental capture values, not table 166 hotspot counts. The client
# generates action children from fitted parts and their widget descriptors.
_EVENT_END_BY_BOAT = {"raft": 16, "skiff": 40, "sloop": 52}


def set_sidepanel_events(session, boat_type=None, *, preview=False,
                         include_npc_target=True, last_slot=None):
    """Advertise the common action ranges, preserving preview-mode masks."""
    if last_slot is None:
        last_slot = _EVENT_END_BY_BOAT.get(getattr(boat_type, "key", None), 16)
    facility_ops = IfEvent.Op1 if preview else IfEvent.Op1 | IfEvent.Op2 | IfEvent.Op3 | IfEvent.Op4
    if_set_events(session, COMP_SIDEPANEL_SWITCH_BUTTON, 0, 12, IfEvent.Op1)
    if_set_events(session, COMP_SIDEPANEL_FACILITIES_CLICKLAYER, 0, last_slot, facility_ops)
    if include_npc_target:
        if_set_events(session, COMP_SIDEPANEL_FACILITIES_NPC_TARGET, 0, last_slot, IfEvent.TgtNpc)
    if_set_events(session, COMP_SIDEPANEL_CREW_ASSIGN_CLICKLAYER, 0, last_slot, IfEvent.Op1)
    if_set_events(session, COMP_SIDEPANEL_CREW_ASSIGN_BACK, 0, 11, IfEvent.Op1)
    if_set_events(session, COMP_SIDEPANEL_CREW_CONTENT_CLICKLAYER, 0, 1, IfEvent.TgtPlayer)
    if_set_events(session, COMP_SIDEPANEL_CREW_RADIO_BUTTONS, 0, 3, IfEvent.Op1)


def open_sidepanel(session, owner=None):
    owner = session if owner is None else owner
    run_client_script(session, CS2_SCRIPT8776, owner.username or "", 1, "", 1)
    run_client_script(session, CS2_SIDEBUTTON_SWITCH, 0)
    _open_sub(session, IF_SIDEPANEL, *SLOT_SIDE0, SUB_OVERLAY, "sailing_sidepanel")
    if_set_events(session, SLOT_STONE0, -1, -1, IfEvent.Op1)
    set_sidepanel_events(session, getattr(owner, "sailing_boat_type", None))
