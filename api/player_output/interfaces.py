"""
OSRS interface system — ported from rsprot + rsmod.

Server-side interface state tracking and compatibility exports
for the IF_* packet family. Follows the patterns in:
  - rsprot: protocol/osrs-243/osrs-243-desktop/.../interfaces/
  - rsmod:  engine/game/.../ui/UserInterfaceMap.kt
  - rsmod:  api/player/.../ui/PlayerInterfaceExtensions.kt

Architecture:
  InterfaceState       — per-player server-side state (open overlays, modals, events)
  build_if_*           — packet payload builders (raw bytes, matching rsprot encoders)
  decode_if_*          — client→server button decoders (matching rsprot decoders)
  IfEvent              — bitmask constants (from rsmod IfEvent.kt)

Usage:
    from api.player_output.interfaces import InterfaceState, IfEvent
    from api.player_output.interfaces import build_if_open_top, build_if_open_sub, build_if_set_text
    from api.player_output.interfaces import build_if_set_events_v2, build_if_close_sub
    from api.player_output.interfaces import decode_if_button, decode_if_buttonx, decode_if_subop
"""

import logging

from net import interface_codecs, interface_output
# Compatibility exports for payload-only callers and tools.
from net.interface_codecs import (
    decode_if_button, decode_if_buttonx, decode_if_subop, decode_if_buttond,
    decode_if_buttont, decode_if_script_trigger,
)
from net.protocol import encode_if_set_events

logger = logging.getLogger("rsprox.interfaces")


# ---------------------------------------------------------------------------
# CombinedId — (interfaceId << 16) | componentId
# Source: rsprot protocol/src/.../util/CombinedId.kt
# ---------------------------------------------------------------------------

def pack_combined(interface_id: int, component_id: int) -> int:
    """Pack interface + component into a combined id.

    CombinedId = (interfaceId & 0xFFFF) << 16 | (componentId & 0xFFFF)
    """
    return interface_codecs.pack_combined(interface_id, component_id)


def unpack_combined(combined: int) -> tuple:
    return interface_codecs.unpack_combined(combined)


# ---------------------------------------------------------------------------
# IfSubType — modal vs overlay
# Source: rsmod engine/game/.../interf/IfSubType.kt
# ---------------------------------------------------------------------------

IF_MODAL = 0    # blocks interaction with underlying interfaces
IF_OVERLAY = 1  # non-blocking overlay


# ---------------------------------------------------------------------------
# IfEvent — bitmask constants for IF_SETEVENTS_V2
# Source: rsmod engine/game/.../interf/IfEvent.kt
#
# The event mask is 64 bits wide. Bits 0-31 go into events1, bits 32-63
# go into events2. In the V2 protocol, bits 1-10 of events1 (the old
# IfButton ops) are ignored — button ops moved to events2 as Op1..Op32.
# ---------------------------------------------------------------------------

class IfEvent:
    """Bitmask constants for IF_SETEVENTS_V2.

    Combine with bitwise OR: IfEvent.Op1 | IfEvent.TgtObj | IfEvent.Depth1
    Split for the wire:
        events1 = mask & 0xFFFFFFFF
        events2 = (mask >> 32) & 0xFFFFFFFF
    """
    # events1 (low 32 bits)
    PauseButton = 1 << 0
    # bits 1-10: deprecated old ops (ignored in V2, kept for reference)
    TgtObj      = 1 << 11
    TgtNpc      = 1 << 12
    TgtLoc      = 1 << 13
    TgtPlayer   = 1 << 14
    TgtInv      = 1 << 15
    TgtCom      = 1 << 16
    Depth1      = 1 << 17
    Depth2      = 2 << 17
    Depth3      = 3 << 17
    Depth4      = 4 << 17
    Depth5      = 5 << 17
    Depth6      = 6 << 17
    Depth7      = 7 << 17
    DragTarget  = 1 << 20
    Target      = 1 << 21
    CrmTarget       = 1 << 22
    IfScriptTrigger = 1 << 23

    # events2 (high 32 bits) — button ops 1-32
    Op1  = 1 << 32
    Op2  = 1 << 33
    Op3  = 1 << 34
    Op4  = 1 << 35
    Op5  = 1 << 36
    Op6  = 1 << 37
    Op7  = 1 << 38
    Op8  = 1 << 39
    Op9  = 1 << 40
    Op10 = 1 << 41
    Op11 = 1 << 42
    Op12 = 1 << 43
    Op13 = 1 << 44
    Op14 = 1 << 45
    Op15 = 1 << 46
    Op16 = 1 << 47
    Op17 = 1 << 48
    Op18 = 1 << 49
    Op19 = 1 << 50
    Op20 = 1 << 51
    Op21 = 1 << 52
    Op22 = 1 << 53
    Op23 = 1 << 54
    Op24 = 1 << 55
    Op25 = 1 << 56
    Op26 = 1 << 57
    Op27 = 1 << 58
    Op28 = 1 << 59
    Op29 = 1 << 60
    Op30 = 1 << 61
    Op31 = 1 << 62
    Op32 = 1 << 63

    @staticmethod
    def split(mask: int) -> tuple:
        """Split a 64-bit event mask into (events1, events2) for the wire.

        events1 = low 32 bits (PauseButton, targets, depth, drag)
        events2 = high 32 bits (Op1..Op32)
        """
        events1 = mask & 0xFFFFFFFF
        events2 = (mask >> 32) & 0xFFFFFFFF
        return (events1, events2)


# ---------------------------------------------------------------------------
# InterfaceState — per-player server-side UI state
# Source: rsmod engine/game/.../ui/UserInterfaceMap.kt
# ---------------------------------------------------------------------------

class InterfaceState:
    """Tracks which interfaces are open for a single player.

    Mirrors rsmod's UserInterfaceMap:
      - top_level:  int — the root interface id (e.g. 161 for resizable)
      - overlays:   {packed_target: interface_id} — non-blocking sub-interfaces
      - modals:     {packed_target: interface_id} — blocking sub-interfaces
      - events:     {(interface_id, component_id): {slot: mask}} — active events

    packed_target = pack_combined(dest_interface_id, dest_component_id)
    """

    def __init__(self):
        self.top_level = -1
        self.overlays = {}      # {packed_target: sub_interface_id}
        self.modals = {}        # {packed_target: sub_interface_id}
        self.events = {}        # {sub_interface_id: {packed_component: {slot: mask}}}

    # --- queries ---

    def contains_overlay(self, interface_id: int) -> bool:
        return interface_id in self.overlays.values()

    def contains_modal(self, interface_id: int) -> bool:
        return interface_id in self.modals.values()

    def get_overlay_target(self, interface_id: int) -> int | None:
        """Find the packed target where this overlay is opened, or None."""
        for packed, iface in self.overlays.items():
            if iface == interface_id:
                return packed
        return None

    def get_modal_target(self, interface_id: int) -> int | None:
        for packed, iface in self.modals.items():
            if iface == interface_id:
                return packed
        return None

    # --- mutations ---

    def set_top_level(self, interface_id: int):
        self.top_level = interface_id

    def open_overlay(self, interface_id: int, dest_interface: int, dest_component: int):
        packed = pack_combined(dest_interface, dest_component)
        self._close_at_target(packed)
        self.overlays[packed] = interface_id

    def open_modal(self, interface_id: int, dest_interface: int, dest_component: int):
        packed = pack_combined(dest_interface, dest_component)
        self._close_at_target(packed)
        self.modals[packed] = interface_id

    def close_overlay(self, interface_id: int) -> int | None:
        """Close an overlay by interface id. Returns packed target or None."""
        packed = self.get_overlay_target(interface_id)
        if packed is not None:
            del self.overlays[packed]
            self._clear_events(interface_id)
        return packed

    def close_modal(self, interface_id: int) -> int | None:
        packed = self.get_modal_target(interface_id)
        if packed is not None:
            del self.modals[packed]
            self._clear_events(interface_id)
        return packed

    def close_all_modals(self) -> list:
        """Close all modals. Returns list of (packed_target, interface_id)."""
        closed = list(self.modals.items())
        for _, iface in closed:
            self._clear_events(iface)
        self.modals.clear()
        return closed

    def set_events(self, interface_id: int, component_id: int,
                   start: int, end: int, mask: int):
        """Record active events for a component range."""
        packed = pack_combined(interface_id, component_id)
        if interface_id not in self.events:
            self.events[interface_id] = {}
        for slot in range(start, end + 1):
            self.events[interface_id][(packed, slot)] = mask

    def has_event(self, interface_id: int, component_id: int,
                  slot: int, event_bit: int) -> bool:
        iface_events = self.events.get(interface_id, {})
        packed = pack_combined(interface_id, component_id)
        mask = iface_events.get((packed, slot), 0)
        return (mask & event_bit) != 0

    # --- internals ---

    def _close_at_target(self, packed_target: int):
        """Close whatever is at a target slot (overlay or modal)."""
        if packed_target in self.overlays:
            iface = self.overlays.pop(packed_target)
            self._clear_events(iface)
        if packed_target in self.modals:
            iface = self.modals.pop(packed_target)
            self._clear_events(iface)

    def _clear_events(self, interface_id: int):
        self.events.pop(interface_id, None)


def gameframe_flag_packets():
    """Yield packet, payload and context for login and gameframe restoration."""
    from api.config.refs import build_component_events
    from api.parsers.component_names import COMPONENT_EVENTS

    for (interface, component), (start, end, mask) in sorted(
            build_component_events(extra=COMPONENT_EVENTS).items()):
        component_name = f"{interface}:{component}"
        yield (*encode_if_set_events(interface, component, start, end, mask),
               f"IF_SETEVENTS({component_name} {component_name})")


# Payload-only compatibility for tools. Gameplay sends packet pairs directly.


def build_if_open_top(interface_id: int) -> bytes:
    return interface_output.open_top(interface_id)[1]


def build_if_open_sub(interface_id: int, dest_interface: int, dest_component: int, sub_type: int = IF_OVERLAY) -> bytes:
    return interface_codecs.open_sub(interface_id, dest_interface, dest_component, sub_type)


def build_if_close_sub(interface_id: int, component_id: int) -> bytes:
    return interface_output.close_sub(interface_id, component_id)[1]


def build_if_move_sub(src_interface: int, src_component: int, dest_interface: int, dest_component: int) -> bytes:
    return interface_output.move_sub(src_interface, src_component, dest_interface, dest_component)[1]


def build_if_set_text(interface_id: int, component_id: int, text: str) -> bytes:
    return interface_output.set_text(interface_id, component_id, text)[1]


def build_if_set_hide(interface_id: int, component_id: int, hidden: bool) -> bytes:
    return interface_output.set_hide(interface_id, component_id, hidden)[1]


def build_if_set_events_v2(interface_id: int, component_id: int, start: int, end: int, events1: int, events2: int) -> bytes:
    return interface_codecs.set_events(interface_id, component_id, start, end, (events2 << 32) | (events1 & 0xffffffff))


def build_if_set_events_from_mask(interface_id: int, component_id: int, start: int, end: int, mask: int) -> bytes:
    return interface_codecs.set_events(interface_id, component_id, start, end, mask)


def build_if_set_object(interface_id: int, component_id: int, obj_id: int, count: int) -> bytes:
    return interface_output.set_object(interface_id, component_id, obj_id, count)[1]


def build_if_set_anim(interface_id: int, component_id: int, anim_id: int) -> bytes:
    return interface_output.set_anim(interface_id, component_id, anim_id)[1]


def build_if_set_npc_head(interface_id: int, component_id: int, npc_id: int) -> bytes:
    return interface_output.set_npc_head(interface_id, component_id, npc_id)[1]


def build_if_set_npc_head_active(interface_id: int, component_id: int, npc_index: int) -> bytes:
    return interface_output.set_npc_head_active(interface_id, component_id, npc_index)[1]


def build_if_set_player_head(interface_id: int, component_id: int) -> bytes:
    return interface_output.set_player_head(interface_id, component_id)[1]


def build_if_set_model_v2(interface_id: int, component_id: int, model_id: int) -> bytes:
    return interface_output.set_model_v2(interface_id, component_id, model_id)[1]


def build_if_set_position(interface_id: int, component_id: int, x: int, y: int) -> bytes:
    return interface_output.set_position(interface_id, component_id, x, y)[1]


def build_if_set_colour(interface_id: int, component_id: int, colour_15bit: int) -> bytes:
    return interface_output.set_colour(interface_id, component_id, colour_15bit)[1]


def build_if_set_angle(interface_id: int, component_id: int, angle_x: int, angle_y: int, zoom: int) -> bytes:
    return interface_output.set_angle(interface_id, component_id, angle_x, angle_y, zoom)[1]


def build_if_set_scroll_pos(interface_id: int, component_id: int, scroll_pos: int) -> bytes:
    return interface_output.set_scroll_pos(interface_id, component_id, scroll_pos)[1]


def build_if_set_rotate_speed(interface_id: int, component_id: int, x_speed: int, y_speed: int) -> bytes:
    return interface_output.set_rotate_speed(interface_id, component_id, x_speed, y_speed)[1]


def build_if_clear_inv(interface_id: int, component_id: int) -> bytes:
    return interface_output.clear_inv(interface_id, component_id)[1]


def build_if_set_player_model_self(interface_id: int, component_id: int, copy_objs: bool = True) -> bytes:
    return interface_output.set_player_model_self(interface_id, component_id, copy_objs)[1]


def build_if_set_player_model_base_colour(interface_id: int, component_id: int, index: int, colour: int) -> bytes:
    return interface_output.set_player_model_base_colour(interface_id, component_id, index, colour)[1]


def build_if_set_player_model_body_type(interface_id: int, component_id: int, body_type: int) -> bytes:
    return interface_output.set_player_model_body_type(interface_id, component_id, body_type)[1]


def build_if_set_player_model_obj(interface_id: int, component_id: int, obj_id: int) -> bytes:
    return interface_output.set_player_model_obj(interface_id, component_id, obj_id)[1]


def build_if_resync_v2(top_level: int, sub_interfaces: list, events: list) -> bytes:
    return interface_output.resync_v2(top_level, sub_interfaces, events)[1]
