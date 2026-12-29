"""Server-side interface mounts, modal state and component permissions."""
import logging

from net.interface_codecs import pack_combined, unpack_combined
from net.protocol import encode_if_set_events

logger = logging.getLogger("rsprox.interfaces")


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

    def __init__(self, bus=None):
        self.bus = bus
        self.top_level = -1
        self.overlays = {}      # {packed_target: sub_interface_id}
        self.overlay_data = {}
        self.keyboard_owners = set()
        self.chat_restore_pending = False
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

    def open_overlay(self, interface_id: int, dest_interface: int, dest_component: int, *, data=None):
        packed = pack_combined(dest_interface, dest_component)
        self.close_at_target(packed)
        self.overlays[packed] = interface_id
        if data is not None:
            self.overlay_data[interface_id] = data

    def move_overlay(self, source, child, dest, dest_child):
        group = self.overlays.pop(pack_combined(source, child), None)
        if group is not None:
            target = pack_combined(dest, dest_child)
            self.close_at_target(target)
            self.overlays[target] = group

    def open_modal(self, interface_id: int, dest_interface: int, dest_component: int):
        packed = pack_combined(dest_interface, dest_component)
        self.close_at_target(packed)
        self.modals[packed] = interface_id

    def close_overlay(self, interface_id: int) -> int | None:
        """Close an overlay by interface id. Returns packed target or None."""
        packed = self.get_overlay_target(interface_id)
        if packed is not None:
            self.close_at_target(packed)
        return packed

    def close_modal(self, interface_id: int) -> int | None:
        packed = self.get_modal_target(interface_id)
        if packed is not None:
            self.close_at_target(packed)
        return packed

    def close_all_modals(self) -> list:
        """Close all modals. Returns list of (packed_target, interface_id)."""
        closed = list(self.modals.items())
        for target, _ in closed:
            self.close_at_target(target)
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

    def close_at_target(self, packed_target: int):
        group = self.overlays.pop(packed_target, None)
        if group is None:
            group = self.modals.pop(packed_target, None)
        if group is not None:
            self.overlay_data.pop(group, None)
            self.clear_events(group)
            self.close_children(group)
        return group

    def clear(self):
        self.top_level = -1
        self.overlays.clear()
        self.overlay_data.clear()
        self.keyboard_owners.clear()
        self.chat_restore_pending = False
        self.modals.clear()
        self.events.clear()

    def close_children(self, interface_id):
        for target in tuple(self.overlays):
            if target >> 16 == interface_id:
                self.close_at_target(target)

    def clear_events(self, interface_id: int):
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
