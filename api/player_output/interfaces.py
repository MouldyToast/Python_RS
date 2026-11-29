"""
OSRS Rev 239 Interface System — ported from rsprot + rsmod.

Server-side interface state tracking and packet encoding/decoding
for the IF_* packet family. Follows the patterns in:
  - rsprot: protocol/osrs-239/osrs-239-desktop/.../interfaces/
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

import struct
import logging

logger = logging.getLogger("rsprox.interfaces")


# ---------------------------------------------------------------------------
# CombinedId — (interfaceId << 16) | componentId
# Source: rsprot protocol/src/.../util/CombinedId.kt
# ---------------------------------------------------------------------------

def pack_combined(interface_id: int, component_id: int) -> int:
    """Pack interface + component into a combined id.

    CombinedId = (interfaceId & 0xFFFF) << 16 | (componentId & 0xFFFF)
    """
    return ((interface_id & 0xFFFF) << 16) | (component_id & 0xFFFF)


def unpack_combined(combined: int) -> tuple:
    """Unpack combined id → (interface_id, component_id).

    Returns -1 for either field if it's 0xFFFF.
    """
    iface = (combined >> 16) & 0xFFFF
    comp = combined & 0xFFFF
    return (-1 if iface == 0xFFFF else iface, -1 if comp == 0xFFFF else comp)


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


# ===================================================================
#  SERVER→CLIENT PACKET BUILDERS
#  Source: rsprot protocol/osrs-239/osrs-239-desktop/.../interfaces/
#
#  Each function returns raw payload bytes. The caller wraps them with
#  PacketWriter.send_raw(ServerProt.IF_*, payload).
#
#  JagBuf encoding methods are imported from protocol_defs_r239.py's
#  JagBuf class.
# ===================================================================

def _jag_buf(capacity=32):
    """Create a JagBuf instance, importing from protocol_defs_r239."""
    from net.protocol_defs_r239 import JagBuf
    return JagBuf(capacity=capacity)


# --- IF_OPENTOP (opcode 96, size 2) ---
# Encoder: p2Alt2(interfaceId)

def build_if_open_top(interface_id: int, *, revision: int = 239) -> bytes:
    """Build IF_OPENTOP payload.

    Opens the root/top-level interface (e.g. 161 for resizable gameframe).
    Revision 239 uses p2Alt2 and revision 243 uses p2Alt3.
    """
    buf = _jag_buf(2)
    if revision == 243:
        buf.p2_alt3(interface_id)
    else:
        buf.p2_alt2(interface_id)
    return buf.to_bytes()


# --- IF_OPENSUB (opcode 7, size 7) ---
# Encoder: p2Alt3(interfaceId) + pCombinedIdAlt3(destCombined) + p1(type)

def build_if_open_sub(interface_id: int, dest_interface: int,
                      dest_component: int, sub_type: int = IF_OVERLAY, *, revision: int = 239) -> bytes:
    """Build IF_OPENSUB payload.

    Opens a sub-interface on a target component.
    Revision 239 uses p2Alt3, p4Alt3, p1. Revision 243 uses p2, p4, p1Alt3.
    type: 0=modal, 1=overlay
    """
    combined = pack_combined(dest_interface, dest_component)
    buf = _jag_buf(7)
    if revision == 243:
        buf.p2(interface_id)
        buf.pdata(combined.to_bytes(4, "big"))
        buf.p1_alt3(sub_type)
    else:
        buf.p2_alt3(interface_id)
        buf.p4_alt3(combined)
        buf.p1(sub_type)
    return buf.to_bytes()


# --- IF_CLOSESUB (opcode 23, size 4) --- @Consistent
# Encoder: pCombinedId(combinedId)

def build_if_close_sub(interface_id: int, component_id: int) -> bytes:
    """Build IF_CLOSESUB payload.

    Closes the sub-interface on a target component.
    Wire: p4(combined) — @Consistent, no alt encoding
    """
    combined = pack_combined(interface_id, component_id)
    buf = _jag_buf(4)
    buf.p4(combined)
    return buf.to_bytes()


# --- IF_MOVESUB (opcode 123, size 8) ---
# Encoder: pCombinedIdAlt1(destCombined) + pCombinedId(srcCombined)

def build_if_move_sub(src_interface: int, src_component: int,
                      dest_interface: int, dest_component: int) -> bytes:
    """Build IF_MOVESUB payload.

    Moves a sub-interface from one target to another.
    Wire: p4Alt1(destCombined) + p4(srcCombined)
    """
    src_combined = pack_combined(src_interface, src_component)
    dest_combined = pack_combined(dest_interface, dest_component)
    buf = _jag_buf(8)
    buf.p4_alt1(dest_combined)
    buf.p4(src_combined)
    return buf.to_bytes()


# --- IF_SETTEXT (opcode 80, VAR_SHORT) ---
# Encoder: pjstr(text) + pCombinedIdAlt2(combined)

def build_if_set_text(interface_id: int, component_id: int, text: str) -> bytes:
    """Build IF_SETTEXT payload.

    Sets text on a component.
    Wire: pjstr(text) + p4Alt2(combined)
    """
    combined = pack_combined(interface_id, component_id)
    buf = _jag_buf(len(text) + 5)
    buf.pjstr(text)
    buf.p4_alt2(combined)
    return buf.to_bytes()


# --- IF_SETHIDE (opcode 63, size 5) ---
# Encoder: pCombinedIdAlt3(combined) + p1Alt1(hidden)

def build_if_set_hide(interface_id: int, component_id: int, hidden: bool) -> bytes:
    """Build IF_SETHIDE payload.

    Shows or hides a component.
    Wire: p4Alt3(combined) + p1Alt1(1 if hidden else 0)
    """
    combined = pack_combined(interface_id, component_id)
    buf = _jag_buf(5)
    buf.p4_alt3(combined)
    buf.p1_alt1(1 if hidden else 0)
    return buf.to_bytes()


# --- IF_SETEVENTS_V2 (opcode 108, size 16) ---
# Encoder: p2Alt2(end) + p4(events2) + p4Alt2(events1) + p2(start) + pCombinedIdAlt3(combined)

def build_if_set_events_v2(interface_id: int, component_id: int,
                           start: int, end: int,
                           events1: int, events2: int, *, revision: int = 239) -> bytes:
    """Build IF_SETEVENTS_V2 payload.

    Enables/disables button ops, targeting, and drag on a component range.

    For convenience, use IfEvent.split(mask) to get (events1, events2) from a
    64-bit combined mask.
    """
    combined = pack_combined(interface_id, component_id)
    buf = _jag_buf(16)
    if revision == 243:
        buf.p4_alt2(events1)
        buf.p2_alt2(start)
        buf.pdata(combined.to_bytes(4, "little"))
        buf.p2_alt1(end)
        buf.pdata((events2 & 0xFFFFFFFF).to_bytes(4, "little"))
    else:
        buf.p2_alt2(end)
        buf.p4(events2)
        buf.p4_alt2(events1)
        buf.p2(start)
        buf.p4_alt3(combined)
    return buf.to_bytes()


def build_if_set_events_from_mask(interface_id: int, component_id: int,
                                  start: int, end: int, mask: int, *, revision: int = 239) -> bytes:
    """Convenience wrapper: takes a 64-bit IfEvent mask instead of split ints."""
    events1, events2 = IfEvent.split(mask)
    return build_if_set_events_v2(interface_id, component_id,
                                  start, end, events1, events2, revision=revision)


# --- IF_SETOBJECT (opcode 106, size 10) ---
# Encoder: pCombinedIdAlt2(combined) + p2Alt2(obj) + p4(count)

def build_if_set_object(interface_id: int, component_id: int,
                        obj_id: int, count: int) -> bytes:
    """Build IF_SETOBJECT payload.

    Sets an item model on a component.
    Wire: p4Alt2(combined) + p2Alt2(objId) + p4(count)
    """
    combined = pack_combined(interface_id, component_id)
    buf = _jag_buf(10)
    buf.p4_alt2(combined)
    buf.p2_alt2(obj_id)
    buf.p4(count)
    return buf.to_bytes()


# --- IF_SETANIM (opcode 59, size 6) ---
# Encoder: pCombinedIdAlt1(combined) + p2Alt1(anim)

def build_if_set_anim(interface_id: int, component_id: int, anim_id: int) -> bytes:
    """Build IF_SETANIM payload.

    Sets an animation on a component (e.g. chathead expression).
    Wire: p4Alt1(combined) + p2Alt1(animId)
    """
    combined = pack_combined(interface_id, component_id)
    buf = _jag_buf(6)
    buf.p4_alt1(combined)
    buf.p2_alt1(anim_id)
    return buf.to_bytes()


# --- IF_SETNPCHEAD (opcode 84, size 6) ---
# Encoder: pCombinedId(combined) + p2Alt3(npcId)

def build_if_set_npc_head(interface_id: int, component_id: int,
                          npc_id: int) -> bytes:
    """Build IF_SETNPCHEAD payload.

    Sets an NPC chathead model on a component.
    Wire: p4(combined) + p2Alt3(npcId)
    """
    combined = pack_combined(interface_id, component_id)
    buf = _jag_buf(6)
    buf.p4(combined)
    buf.p2_alt3(npc_id)
    return buf.to_bytes()


# --- IF_SETNPCHEAD_ACTIVE (opcode 89, size 6) ---
# Encoder: p2Alt2(npcIndex) + pCombinedIdAlt2(combined)

def build_if_set_npc_head_active(interface_id: int, component_id: int,
                                 npc_index: int) -> bytes:
    """Build IF_SETNPCHEAD_ACTIVE payload.

    Sets a chathead from a live NPC by its world index.
    Wire: p2Alt2(npcIndex) + p4Alt2(combined)
    """
    combined = pack_combined(interface_id, component_id)
    buf = _jag_buf(6)
    buf.p2_alt2(npc_index)
    buf.p4_alt2(combined)
    return buf.to_bytes()


# --- IF_SETPLAYERHEAD (opcode 120, size 4) ---
# Encoder: pCombinedIdAlt2(combined)

def build_if_set_player_head(interface_id: int, component_id: int) -> bytes:
    """Build IF_SETPLAYERHEAD payload.

    Sets the local player's chathead on a component.
    Wire: p4Alt2(combined)
    """
    combined = pack_combined(interface_id, component_id)
    buf = _jag_buf(4)
    buf.p4_alt2(combined)
    return buf.to_bytes()


# --- IF_SETMODEL_V2 (opcode 142, size 8) ---
# Encoder: p4Alt2(modelId) + pCombinedIdAlt1(combined)

def build_if_set_model_v2(interface_id: int, component_id: int,
                          model_id: int) -> bytes:
    """Build IF_SETMODEL_V2 payload.

    Sets a 3D model on a component.
    Wire: p4Alt2(modelId) + p4Alt1(combined)
    """
    combined = pack_combined(interface_id, component_id)
    buf = _jag_buf(8)
    buf.p4_alt2(model_id)
    buf.p4_alt1(combined)
    return buf.to_bytes()


# --- IF_SETPOSITION (opcode 102, size 8) ---
# Encoder: p2Alt3(y) + pCombinedIdAlt2(combined) + p2Alt3(x)

def build_if_set_position(interface_id: int, component_id: int,
                          x: int, y: int) -> bytes:
    """Build IF_SETPOSITION payload.

    Wire: p2Alt3(y) + p4Alt2(combined) + p2Alt3(x)
    """
    combined = pack_combined(interface_id, component_id)
    buf = _jag_buf(8)
    buf.p2_alt3(y)
    buf.p4_alt2(combined)
    buf.p2_alt3(x)
    return buf.to_bytes()


# --- IF_SETCOLOUR (opcode 55, size 6) ---
# Encoder: p2(colour15bit) + pCombinedIdAlt2(combined)

def build_if_set_colour(interface_id: int, component_id: int,
                        colour_15bit: int) -> bytes:
    """Build IF_SETCOLOUR payload.

    Sets a 15-bit packed RGB colour on a component.
    Wire: p2(colour) + p4Alt2(combined)
    """
    combined = pack_combined(interface_id, component_id)
    buf = _jag_buf(6)
    buf.p2(colour_15bit)
    buf.p4_alt2(combined)
    return buf.to_bytes()


# --- IF_SETANGLE (opcode 17, size 10) ---
# Encoder: pCombinedIdAlt3(combined) + p2(zoom) + p2(angleX) + p2Alt3(angleY)

def build_if_set_angle(interface_id: int, component_id: int,
                       angle_x: int, angle_y: int, zoom: int) -> bytes:
    """Build IF_SETANGLE payload.

    Sets model rotation and zoom on a component.
    Wire: p4Alt3(combined) + p2(zoom) + p2(angleX) + p2Alt3(angleY)
    """
    combined = pack_combined(interface_id, component_id)
    buf = _jag_buf(10)
    buf.p4_alt3(combined)
    buf.p2(zoom)
    buf.p2(angle_x)
    buf.p2_alt3(angle_y)
    return buf.to_bytes()


# --- IF_SETSCROLLPOS (opcode 82, size 6) ---
# Encoder: pCombinedIdAlt3(combined) + p2(scrollPos)

def build_if_set_scroll_pos(interface_id: int, component_id: int,
                            scroll_pos: int) -> bytes:
    """Build IF_SETSCROLLPOS payload.

    Wire: p4Alt3(combined) + p2(scrollPos)
    """
    combined = pack_combined(interface_id, component_id)
    buf = _jag_buf(6)
    buf.p4_alt3(combined)
    buf.p2(scroll_pos)
    return buf.to_bytes()


# --- IF_SETROTATESPEED (opcode 14, size 8) ---
# Encoder: p2(ySpeed) + p2Alt2(xSpeed) + pCombinedIdAlt3(combined)

def build_if_set_rotate_speed(interface_id: int, component_id: int,
                              x_speed: int, y_speed: int) -> bytes:
    """Build IF_SETROTATESPEED payload.

    Wire: p2(ySpeed) + p2Alt2(xSpeed) + p4Alt3(combined)
    """
    combined = pack_combined(interface_id, component_id)
    buf = _jag_buf(8)
    buf.p2(y_speed)
    buf.p2_alt2(x_speed)
    buf.p4_alt3(combined)
    return buf.to_bytes()


# --- IF_CLEARINV (opcode 94, size 4) ---
# Encoder: pCombinedIdAlt2(combined)

def build_if_clear_inv(interface_id: int, component_id: int) -> bytes:
    """Build IF_CLEARINV payload.

    Clears inventory display on a component.
    Wire: p4Alt2(combined)
    """
    combined = pack_combined(interface_id, component_id)
    buf = _jag_buf(4)
    buf.p4_alt2(combined)
    return buf.to_bytes()


# --- IF_SETPLAYERMODEL_SELF (opcode 121, size 5) ---
# Encoder: p1Alt3(copyObjs) + pCombinedId(combined)

def build_if_set_player_model_self(interface_id: int, component_id: int,
                                   copy_objs: bool = True) -> bytes:
    """Build IF_SETPLAYERMODEL_SELF payload.

    Wire: p1Alt3(copyObjs) + p4(combined)
    """
    combined = pack_combined(interface_id, component_id)
    buf = _jag_buf(5)
    buf.p1_alt3(1 if copy_objs else 0)
    buf.p4(combined)
    return buf.to_bytes()


# --- IF_SETPLAYERMODEL_BASECOLOUR (opcode 16, size 6) ---
# Encoder: p1(index) + p1(colour) + pCombinedId(combined)

def build_if_set_player_model_base_colour(interface_id: int, component_id: int,
                                          index: int, colour: int) -> bytes:
    """Build IF_SETPLAYERMODEL_BASECOLOUR payload.

    Wire: p1(index) + p1(colour) + p4(combined)
    """
    combined = pack_combined(interface_id, component_id)
    buf = _jag_buf(6)
    buf.p1(index)
    buf.p1(colour)
    buf.p4(combined)
    return buf.to_bytes()


# --- IF_SETPLAYERMODEL_BODYTYPE (opcode 100, size 5) ---
# Encoder: pCombinedIdAlt2(combined) + p1(bodyType)

def build_if_set_player_model_body_type(interface_id: int, component_id: int,
                                        body_type: int) -> bytes:
    """Build IF_SETPLAYERMODEL_BODYTYPE payload.

    Wire: p4Alt2(combined) + p1(bodyType)
    """
    combined = pack_combined(interface_id, component_id)
    buf = _jag_buf(5)
    buf.p4_alt2(combined)
    buf.p1(body_type)
    return buf.to_bytes()


# --- IF_SETPLAYERMODEL_OBJ (opcode 98, size 8) ---
# Encoder: pCombinedIdAlt2(combined) + p4Alt3(objId)

def build_if_set_player_model_obj(interface_id: int, component_id: int,
                                  obj_id: int) -> bytes:
    """Build IF_SETPLAYERMODEL_OBJ payload.

    Wire: p4Alt2(combined) + p4Alt3(objId)
    """
    combined = pack_combined(interface_id, component_id)
    buf = _jag_buf(8)
    buf.p4_alt2(combined)
    buf.p4_alt3(obj_id)
    return buf.to_bytes()


# --- IF_RESYNC_V2 (opcode 25, VAR_SHORT) --- @Consistent
# Encoder: p2(topLevel) + p2(subCount) + [pCombinedId+p2+p1]* + [pCombinedId+p2+p2+p4+p4]*

def build_if_resync_v2(top_level: int,
                       sub_interfaces: list,
                       events: list) -> bytes:
    """Build IF_RESYNC_V2 payload.

    Bulk sync of all open interfaces and their events.
    sub_interfaces: [(dest_combined, interface_id, type), ...]
    events:         [(combined, start, end, events1, events2), ...]

    Wire (@Consistent — no alt encoding):
        p2(topLevel) + p2(subCount)
        + N × [p4(destCombined) + p2(interfaceId) + p1(type)]
        + M × [p4(combined) + p2(start) + p2(end) + p4(events1) + p4(events2)]
    """
    sub_size = 7 * len(sub_interfaces)
    evt_size = 16 * len(events)
    buf = _jag_buf(4 + sub_size + evt_size)
    buf.p2(top_level)
    buf.p2(len(sub_interfaces))
    for dest_combined, iface_id, if_type in sub_interfaces:
        buf.p4(dest_combined)
        buf.p2(iface_id)
        buf.p1(if_type)
    for combined, start, end, ev1, ev2 in events:
        buf.p4(combined)
        buf.p2(start)
        buf.p2(end)
        buf.p4(ev1)
        buf.p4(ev2)
    return buf.to_bytes()


# ===================================================================
#  CLIENT→SERVER PACKET DECODERS
#  Source: rsprot protocol/osrs-239/osrs-239-desktop/.../buttons/
#
#  These decode raw payload bytes into dicts matching the rsprot model.
# ===================================================================

def _g1(data, pos):
    return data[pos], pos + 1

def _g2(data, pos):
    return struct.unpack_from(">H", data, pos)[0], pos + 2

def _g4(data, pos):
    return struct.unpack_from(">i", data, pos)[0], pos + 4

def _g2_unsigned_or_minus1(val):
    return -1 if val == 0xFFFF else val


# --- IF_BUTTON (opcode 51, size 4) --- @Consistent
# Decoder: gCombinedId() → If1Button(combinedId)

def decode_if_button(data: bytes) -> dict:
    """Decode IF_BUTTON (legacy if1 button, 4 bytes).

    Wire: g4(combinedId) — @Consistent
    Returns: {interface_id, component_id, combined_id}
    """
    combined, _ = _g4(data, 0)
    iface, comp = unpack_combined(combined)
    return {"interface_id": iface, "component_id": comp, "combined_id": combined}


# --- IF_BUTTONX (opcode 47, size 9) --- @Consistent
# Decoder: gCombinedId() + g2(sub) + g2(obj) + g1(op) → If3Button

def decode_if_buttonx(data: bytes) -> dict:
    """Decode IF_BUTTONX (if3 button with sub/obj, 9 bytes).

    Wire: g4(combined) + g2(sub) + g2(obj) + g1(op) — @Consistent
    Returns: {interface_id, component_id, sub, obj, op}
    """
    pos = 0
    combined, pos = _g4(data, pos)
    sub, pos = _g2(data, pos)
    obj, pos = _g2(data, pos)
    op, pos = _g1(data, pos)
    iface, comp = unpack_combined(combined)
    return {
        "interface_id": iface,
        "component_id": comp,
        "sub": _g2_unsigned_or_minus1(sub),
        "obj": _g2_unsigned_or_minus1(obj),
        "op": op,
    }


# --- IF_SUBOP (opcode 40, size 10) --- @Consistent
# Decoder: gCombinedId() + g2(sub) + g2(obj) + g1(op) + g1(subop)

def decode_if_subop(data: bytes) -> dict:
    """Decode IF_SUBOP (submenu option, 10 bytes).

    Wire: g4(combined) + g2(sub) + g2(obj) + g1(op) + g1(subop) — @Consistent
    Returns: {interface_id, component_id, sub, obj, op, subop}
    """
    pos = 0
    combined, pos = _g4(data, pos)
    sub, pos = _g2(data, pos)
    obj, pos = _g2(data, pos)
    op, pos = _g1(data, pos)
    subop, pos = _g1(data, pos)
    iface, comp = unpack_combined(combined)
    return {
        "interface_id": iface,
        "component_id": comp,
        "sub": _g2_unsigned_or_minus1(sub),
        "obj": _g2_unsigned_or_minus1(obj),
        "op": op,
        "subop": subop,
    }


# --- IF_BUTTOND (opcode 48, size 16) --- OBFUSCATED
# Decoder: gCombinedIdAlt1(selected) + g2Alt1(selectedObj) + g2Alt3(selectedSub)
#        + gCombinedId(target) + g2Alt2(targetObj) + g2Alt2(targetSub)

def decode_if_buttond(data: bytes) -> dict:
    """Decode IF_BUTTOND (drag between components, 16 bytes).

    Wire (obfuscated):
        g4Alt1(selectedCombined) + g2Alt1(selectedObj) + g2Alt3(selectedSub)
      + g4(targetCombined) + g2Alt2(targetObj) + g2Alt2(targetSub)

    Returns: {sel_interface, sel_component, sel_sub, sel_obj,
              tgt_interface, tgt_component, tgt_sub, tgt_obj}
    """
    from net.protocol_defs_r239 import JagBuf
    buf = JagBuf(data=data)
    sel_combined = buf.g4_alt1()
    sel_obj = buf.g2_alt1()
    sel_sub = buf.g2_alt3()
    tgt_combined = buf.g4()
    tgt_obj = buf.g2_alt2()
    tgt_sub = buf.g2_alt2()
    si, sc = unpack_combined(sel_combined)
    ti, tc = unpack_combined(tgt_combined)
    return {
        "sel_interface": si, "sel_component": sc,
        "sel_sub": _g2_unsigned_or_minus1(sel_sub),
        "sel_obj": _g2_unsigned_or_minus1(sel_obj),
        "tgt_interface": ti, "tgt_component": tc,
        "tgt_sub": _g2_unsigned_or_minus1(tgt_sub),
        "tgt_obj": _g2_unsigned_or_minus1(tgt_obj),
    }


# --- IF_BUTTONT (opcode 27, size 16) --- OBFUSCATED
# Decoder: gCombinedId(target) + g2Alt2(selectedSub) + g2Alt3(targetObj)
#        + g2Alt1(targetSub) + g2Alt2(selectedObj) + gCombinedIdAlt2(selected)

def _g_varint2(data, pos):
    """Unsigned LEB128 varint (RSProt gVarInt2)."""
    value = 0
    bits = 0
    while pos < len(data):
        temp = data[pos]; pos += 1
        value |= (temp & 0x7F) << bits
        bits += 7
        if temp <= 0x7F:
            break
    return value, pos


def _g_varint2s(data, pos):
    """Signed zigzag varint (RSProt gVarInt2s)."""
    unsigned, pos = _g_varint2(data, pos)
    return (unsigned >> 1) ^ -(unsigned & 1), pos


def decode_if_script_trigger(data: bytes) -> dict:
    """Decode IF_SCRIPT_TRIGGER (opcode 56, var_short).

    Rev-239 wire (RSProt IfScriptTriggerDecoder, non-@Consistent):
      g2Alt3(sub) + g2(obj) + g4Alt1(combined) + g4Alt1(crc)
      + typed trigger args encoded as gVarInt2s per int param.
    """
    raw_sub = struct.unpack_from(">H", data, 0)[0]
    sub = (((raw_sub >> 8) - 128) & 0xFF) | ((raw_sub & 0xFF) << 8)
    obj = struct.unpack_from(">H", data, 2)[0]
    combined = struct.unpack_from("<I", data, 4)[0]
    crc = struct.unpack_from("<i", data, 8)[0]
    payload = data[12:]
    iface = (combined >> 16) & 0xFFFF
    comp = combined & 0xFFFF
    trigger_args = []
    pos = 0
    while pos < len(payload):
        val, pos = _g_varint2s(payload, pos)
        trigger_args.append(val)
    return {
        "interface_id": iface,
        "component_id": comp,
        "sub": sub if sub != 0xFFFF else -1,
        "crc": crc,
        "obj": obj if obj != 0xFFFF else -1,
        "payload": payload,
        "trigger_args": trigger_args,
    }


def decode_if_buttont(data: bytes) -> dict:
    """Decode IF_BUTTONT (use item on component, 16 bytes).

    Wire (obfuscated):
        g4(targetCombined) + g2Alt2(selectedSub) + g2Alt3(targetObj)
      + g2Alt1(targetSub) + g2Alt2(selectedObj) + g4Alt2(selectedCombined)

    Returns: {sel_interface, sel_component, sel_sub, sel_obj,
              tgt_interface, tgt_component, tgt_sub, tgt_obj}
    """
    from net.protocol_defs_r239 import JagBuf
    buf = JagBuf(data=data)
    tgt_combined = buf.g4()
    sel_sub = buf.g2_alt2()
    tgt_obj = buf.g2_alt3()
    tgt_sub = buf.g2_alt1()
    sel_obj = buf.g2_alt2()
    sel_combined = buf.g4_alt2()
    si, sc = unpack_combined(sel_combined)
    ti, tc = unpack_combined(tgt_combined)
    return {
        "sel_interface": si, "sel_component": sc,
        "sel_sub": _g2_unsigned_or_minus1(sel_sub),
        "sel_obj": _g2_unsigned_or_minus1(sel_obj),
        "tgt_interface": ti, "tgt_component": tc,
        "tgt_sub": _g2_unsigned_or_minus1(tgt_sub),
        "tgt_obj": _g2_unsigned_or_minus1(tgt_obj),
    }
