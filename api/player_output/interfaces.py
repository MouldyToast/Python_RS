"""Revision-243 interface event masks and gameframe output."""

from net.interface_codecs import pack_combined, unpack_combined
from net.protocol import encode_if_set_events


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


def gameframe_flag_packets(ui):
    """Record the canonical login grants once and encode their client targets."""
    from api.config.refs import build_component_events
    from api.parsers.component_names import COMPONENT_EVENTS

    for (interface, component), (start, end, mask) in sorted(
            build_component_events(extra=COMPONENT_EVENTS).items()):
        ui.events.add(interface, component, start, end, mask)
        key = pack_combined(interface, component)
        target = unpack_combined(ui.gameframe.get(key, key))
        yield (*encode_if_set_events(*target, start, end, mask),
               f"IF_SETEVENTS({interface}:{component})")
