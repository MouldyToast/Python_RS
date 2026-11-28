"""
content/worldmap.py — World Map (interface 595).

OpenRune equivalent: content/interfaces/worldmap/.../WorldMapScript.kt
plus api/net/.../handlers/ClickWorldMapHandler.kt. Ported 1:1; the
differences are noted inline.

── How little the server actually owns ──────────────────────────────
Interface 595's root component (595:0 `universe`) carries
`onload=worldmap_init(...)` in the cache, so the entire map — map
list, key/legend, zoom, toggles, search, drag-resize, the map render
itself — is built client-side the moment the server opens 595 into a
slot. There is no map data to transmit and no per-map state to track.

The server owns exactly five things:

  1. Orb ops       orbs:worldmap (160:55) carries `events=30` in the
                   cache, i.e. Op1|Op2|Op3|Op4 are pre-authorised —
                   no IF_SETEVENTS needed. Ops are:
                     op1  contextual ("View <Gauntlet/Castle> Map"),
                          set by ~orbs_worldmap_op1; absent normally
                     op2  Floating World Map
                     op3  Fullscreen World Map
                     op4  Minimise / Restore Minimap
  2. Close         worldmap:close (595:38) and worldmap:esckey (595:4),
                   both `events=2` in cache. esckey is bound to Escape
                   by worldmap_init's trailing if_setopkey.
  3. Legend toggle worldmap:key_toggle (595:24) → varbit
                   worldmap_disable_key (10294). The client also runs
                   its own onop for instant feedback; the server owns
                   the persistent value.
  4. You-are-here  RUNCLIENTSCRIPT 1749 (clientscript
                   worldmap_transmitdata) sets the three map marker
                   varcs. See _send_map_markers.
  5. Teleport      the TELEPORT client packet (opcode 50). See
                   _handle_teleport.

── Floating vs fullscreen ───────────────────────────────────────────
Both open interface 595 on the *floater* slot. The difference is which
gameframe is underneath:

  floating    595 → floater on the player's normal toplevel
              (161 toplevel_osrs_stretch / 164 / 548)
  fullscreen  gameframe moves to 165 (toplevel_display), then 595 →
              that frame's floater (165:41)

165 is a real, complete gameframe — it has all 33 slots 161 has. The
client's own [proc,worldmap_window_set] branches on
`~toplevel_getcomponents = enum_1132` (which resolves to
`if_gettop = toplevel_display`) and, when true, forces the map window
to fill the frame instead of being a draggable resizable window. That
branch *is* fullscreen mode — the server just has to put the player on
165 and the client does the rest.

ORDER MATTERS. IF_OPENTOP tears down every sub the server does not
explicitly IF_MOVESUB across, and move_gameframe only moves the login
overlay table (gf.overlays) — the floater is not in it. So:

  open  fullscreen:  move frame FIRST, then open 595
  close fullscreen:  close 595 FIRST, then move frame back

Opening 595 before the move would orphan it on the old frame's floater
and the map would silently vanish. Both orders below are deliberate.

── Click-to-teleport ────────────────────────────────────────────────
There is no CS2 path to send a map coordinate to the server —
worldmap_overview_click only pans, worldmap_findcoordinmap is a pure
client-side lookup, and the opworldmapelement triggers are client
triggers, not packets. The vanilla client does however have a
dedicated packet for this: TELEPORT, opcode 50, 9 bytes.

rsprot's rev-239 Teleport model documents three senders, all gated on
the client believing the player is a J-Mod:
  1. ctrl+shift+scroll  → change plane
  2. orb of oculus      → periodic camera sync (oculusSyncValue != 0)
  3. ctrl+shift+click on the world map → teleport to that coord

"J-Mod" is `staffModLevel == 2` in the login response
(rsmod constants.mod_clientcode_jmod = 2). game_server.py must send 2
for any of this to reach us — see worldmap_patch_v1.md §4.

NOTE: the gesture is ctrl+shift+click, not double-click. Double-click
is not something the vanilla client reports to the server at all; it
would need a RuneLite-side change. This is the native mechanism.
"""

import logging
import struct

from engine.events.event_bus import PluginScript
from engine.game.movement import telejump
from api.script.script_dsl import on_if_button_id, on_player_login
from api.config.refs import components, interfaces, varbits as refs_varbits
from api.player_output.ui_api import (
    if_open_overlay, if_close_sub, run_client_script, mes,
)
from content.gameframe import move_gameframe
from api.player_output.output import _synth_sound
from net.protocol_defs_r239 import ClientProt

logger = logging.getLogger("rsprox.worldmap")


# ── Cache ids ────────────────────────────────────────────────────────
# [clientscript,worldmap_transmitdata](coord, coord, coord)
#   %worldmap_youarehere, %worldmap_clue, %worldmap_gravestone = ...
CS2_WORLDMAP_TRANSMITDATA = 1749

# sound_synth(synth_2266, 1, 0) — the synth the client's own world map
# scripts use for their UI clicks (worldmap_key_toggle,
# worldmap_toggles_op). Unnamed in synth.sym.
SYNTH_WORLDMAP_CLICK = 2266

# Null coord in CS2 is -1. clue/gravestone markers are unimplemented.
COORD_NULL = -1

# Gameframe hosting the fullscreen map.
TOPLEVEL_DISPLAY = 165

# Orb interface swapped in when the minimap is minimised (op4).
IFACE_ORBS = 160
IFACE_ORBS_NOMAP = 895


# ── Teleport policy ──────────────────────────────────────────────────
# The TELEPORT packet is only reachable at all because we hand the
# client staffModLevel=2, so this is already a deliberate opt-in. The
# switch stays here so it can be turned off without touching login.
TELEPORT_ENABLED = True

# The packet carries a level, used by the ctrl+shift+scroll plane
# change. OpenRune's ClickWorldMapHandler discards it and reuses
# player.level. We honour it, because dropping it makes plane changes
# silently no-op — but the project's map/rebuild pipeline is
# level-0-centric (see commands.py "Known limits"), so flip this to
# False if non-zero planes misbehave.
TELEPORT_USE_PACKET_LEVEL = True

# Same bounds ::tele enforces.
_X_MIN, _X_MAX = 1024, 4096
_Z_MIN, _Z_MAX = 1024, 12000


def pack_coord(x, z, level):
    """CS2 coord packing — rsmod CoordGrid.packed.

    Z_BIT_COUNT=14, X_BIT_COUNT=14, LEVEL_BIT_COUNT=2, with
    Z_BIT_OFFSET=0, so: (level << 28) | (x << 14) | z.
    """
    return ((level & 0x3) << 28) | ((x & 0x3FFF) << 14) | (z & 0x3FFF)


def _send_map_markers(session):
    """RUNCLIENTSCRIPT 1749 — set the map's three marker varcs.

    OpenRune sends a single argument here; the rev-239 script signature
    is (coord, coord, coord), so we send all three and null the two we
    don't implement. Passing too few would leave the client reading
    past the end of the argument list.
    """
    packed = pack_coord(session.cur_x, session.cur_z, session.cur_level)
    run_client_script(session, CS2_WORLDMAP_TRANSMITDATA,
                      packed, COORD_NULL, COORD_NULL)
    session._worldmap_marker = (session.cur_x, session.cur_z,
                                session.cur_level)


def _floater(session):
    """The floater slot, named canonically. ui_api.translate_target
    rewrites 161:18 → 165:41 (or 548/164's slot) at send time from
    session.current_toplevel, so this stays frame-agnostic."""
    return components.toplevel_osrs_stretch_floater


def is_open(session):
    return bool(getattr(session, "_worldmap_open", False))


def is_fullscreen(session):
    return bool(getattr(session, "_worldmap_fullscreen", False))


# ── Open / close ─────────────────────────────────────────────────────

def open_floating(session):
    """OpenRune Player.openMapOverlay()."""
    if is_open(session):
        return
    _send_map_markers(session)
    if_open_overlay(session, interfaces.worldmap)
    session._worldmap_open = True
    session._worldmap_fullscreen = False
    logger.info(f"[{session.username}] world map opened (floating)")


def open_fullscreen(session):
    """OpenRune Player.openFullscreen().

    Frame move happens BEFORE the sub open — see the module docstring.
    OpenRune can move after because it defers the move into a softQueue
    and the engine reconciles; we send immediately, so the order is
    load-bearing.
    """
    if is_open(session):
        return
    prev = getattr(session, "current_toplevel", None) or 161
    if not move_gameframe(session, TOPLEVEL_DISPLAY,
                          orb_interface=_current_orb_interface(session)):
        # Frame move refused (no FRAME_TARGETS entry). Fall back to
        # floating rather than leaving the orb click dead.
        logger.warning(f"[{session.username}] fullscreen map unavailable — "
                       f"falling back to floating")
        open_floating(session)
        return
    session._worldmap_prev_toplevel = prev
    _send_map_markers(session)
    if_open_overlay(session, interfaces.worldmap)
    session._worldmap_open = True
    session._worldmap_fullscreen = True
    logger.info(f"[{session.username}] world map opened (fullscreen, "
                f"{prev}→{TOPLEVEL_DISPLAY})")


def close_map(session):
    """OpenRune Player.closeMap().

    Sub close BEFORE the frame move back — mirror of open_fullscreen.
    """
    if not is_open(session):
        return
    if_close_sub(session, _floater(session), "worldmap")
    session._worldmap_open = False
    if is_fullscreen(session):
        dest = getattr(session, "_worldmap_prev_toplevel", None) or 161
        move_gameframe(session, dest,
                       orb_interface=_current_orb_interface(session))
        session._worldmap_fullscreen = False
        session._worldmap_prev_toplevel = None
    logger.info(f"[{session.username}] world map closed")


def _current_orb_interface(session):
    """Which orbs interface is currently on the orbs slot.

    _switch_gameframe hardcodes 160 on its re-open; here we track the
    minimised variant so a fullscreen round-trip doesn't silently
    un-minimise the minimap.
    """
    return getattr(session, "_orbs_interface", IFACE_ORBS)


# ── Handlers ─────────────────────────────────────────────────────────

class WorldMapPlugin(PluginScript):
    def startup(self, bus, server):

        # --- orb (160:55, and the minimised variant 895:53) ---------
        def orb_click(session, op, sub=-1, **_):
            _synth_sound(session, SYNTH_WORLDMAP_CLICK)
            if op == 4:
                _toggle_minimap(session)
                return
            if is_open(session):
                # The client relabels op2 to "Close Floating panel"
                # once the floater is occupied (orbs_worldmap_setup),
                # so a second click is a close.
                close_map(session)
                return
            if op == 3:
                open_fullscreen(session)
            else:
                # op2 normally; op1 is the contextual Gauntlet/Castle
                # Drakan map, which needs a per-area wma the client
                # picks itself — floating is the correct host for it.
                open_floating(session)

        for comp in (components.orbs_worldmap,
                     components.orbs_nomap_worldmap):
            if comp is not None:
                on_if_button_id(bus, comp[0], comp[1], orb_click)

        # --- close: X button and the Escape-bound esckey layer -------
        def close_click(session, op, sub=-1, **_):
            _synth_sound(session, SYNTH_WORLDMAP_CLICK)
            close_map(session)

        for comp in (components.worldmap_close,
                     components.worldmap_esckey):
            if comp is not None:
                on_if_button_id(bus, comp[0], comp[1], close_click)

        # --- legend show/hide ---------------------------------------
        vb_key = refs_varbits.worldmap_disable_key

        def key_toggle(session, op, sub=-1, **_):
            cur = session.varps.get_varbit(vb_key)
            session.varps.set_varbit(vb_key, 0 if cur else 1)
            logger.info(f"[{session.username}] world map legend "
                        f"{'shown' if cur else 'hidden'}")

        if components.worldmap_key_toggle is not None:
            on_if_button_id(bus, *components.worldmap_key_toggle, key_toggle)

        # --- click-to-teleport packets ------------------------------
        # CLICKWORLDMAP (99) is the one that actually fires on a map
        # click — no staff level, no modifier keys. rsprot documents it
        # as the double-click packet, left over from an unreleased
        # pre-eoc "destination marker" feature; the client still sends
        # it, so we use it as the teleport trigger.
        server.packet_registry.register(ClientProt.CLICKWORLDMAP[0],
                                        _handle_click_worldmap)
        # TELEPORT (50) is the ctrl+shift+click variant. Only reachable
        # if login hands out staffModLevel 2 — kept so that path works
        # too, harmless otherwise.
        server.packet_registry.register(ClientProt.TELEPORT[0],
                                        _handle_teleport)

        # --- you-are-here marker ------------------------------------
        # OpenRune uses onPlayerCoordsChanged. We have no such event,
        # so poll on player_tick — guarded to a tuple compare and only
        # while the map is actually open, so it costs nothing the rest
        # of the time.
        def tick(session=None, tick=None, **_):
            if session is None or not is_open(session):
                return
            here = (session.cur_x, session.cur_z, session.cur_level)
            if here == getattr(session, "_worldmap_marker", None):
                return
            _send_map_markers(session)

        bus.subscribe_unbound("player_tick", tick)

        def login(session=None, send=None, **_):
            if session is None:
                return
            session._worldmap_open = False
            session._worldmap_fullscreen = False
            session._worldmap_prev_toplevel = None
            session._worldmap_marker = None
            # OpenRune: player.orbsMinimized = false on login. The
            # login overlay table already opens plain orbs (160).
            session._orbs_interface = IFACE_ORBS
            if refs_varbits.minimap_toggle is not None:
                session.varps.set_varbit(refs_varbits.minimap_toggle, 0)

        on_player_login(bus, login)

        logger.info("WorldMapPlugin: orb ops 1-4, close/esckey, legend "
                    f"toggle, CLICKWORLDMAP(opcode "
                    f"{ClientProt.CLICKWORLDMAP[0]}) + TELEPORT(opcode "
                    f"{ClientProt.TELEPORT[0]}) registered")


def _toggle_minimap(session):
    """Orb op4 — Minimise / Restore Minimap.

    OpenRune swaps the whole orbs interface between 160 (with minimap)
    and 895 orbs_nomap (without) on the orbs slot, and flips
    varbit minimap_toggle so the client's orbs_worldmap_setup
    repositions the orb and relabels op4.
    """
    from api.player_output.ui_api import _open_sub, SUB_OVERLAY

    vb = refs_varbits.minimap_toggle
    minimised = bool(session.varps.get_varbit(vb)) if vb is not None else \
        (getattr(session, "_orbs_interface", IFACE_ORBS) == IFACE_ORBS_NOMAP)

    dest_if = IFACE_ORBS if minimised else IFACE_ORBS_NOMAP
    _open_sub(session, dest_if,
              *components.toplevel_osrs_stretch_orbs,
              SUB_OVERLAY, f"orbs→{dest_if} (minimap toggle)")
    session._orbs_interface = dest_if
    if vb is not None:
        session.varps.set_varbit(vb, 0 if minimised else 1)
    logger.info(f"[{session.username}] minimap "
                f"{'restored' if minimised else 'minimised'} "
                f"(orbs → {dest_if})")


def _handle_click_worldmap(session, payload, players=None):
    """CLICKWORLDMAP (opcode 99, 4 bytes) — click on the world map.

    rsprot rev-239 ClickWorldMapDecoder:
        g4Alt1  packed coord     g4Alt1 is readIntLE — LITTLE endian

    Packing is rsprot's CoordGrid: (level << 28) | (x << 14) | z.

    Confirmed against a live capture: payload 04 4c d0 01 decodes LE to
    30428164 -> level 0, x 1857, z 3076. Read big-endian the same bytes
    give x 4403, which is outside the world, so the endianness is not
    ambiguous.

    Unlike TELEPORT this is not gated on staffModLevel — the client
    sends it for any player.
    """
    if not TELEPORT_ENABLED:
        return
    if payload is None or len(payload) < 4:
        logger.warning(f"[{session.username}] CLICKWORLDMAP: short payload "
                       f"({0 if payload is None else len(payload)}B)")
        return

    packed = struct.unpack("<I", payload[:4])[0]
    level = (packed >> 28) & 0x3
    x = (packed >> 14) & 0x3FFF
    z = packed & 0x3FFF

    if not TELEPORT_USE_PACKET_LEVEL:
        level = session.cur_level
    if not (_X_MIN <= x <= _X_MAX and _Z_MIN <= z <= _Z_MAX):
        logger.warning(f"[{session.username}] CLICKWORLDMAP: ({x},{z}) out "
                       f"of world bounds — ignored")
        return
    if (x, z, level) == (session.cur_x, session.cur_z, session.cur_level):
        return

    telejump(session, x, z, level)
    mes(session, f"Teleported to ({x}, {z}, level {level}).")
    logger.info(f"[{session.username}] world map click teleport → "
                f"({x},{z},L{level})")


def _handle_teleport(session, payload, players=None):
    """TELEPORT (opcode 50, 9 bytes).

    Wire format, from rsprot rev-239 TeleportDecoder:
        g4      oculusSyncValue   signed int, big endian
        g1Alt1  level             (b - 128) & 0xFF
        g2      z                 unsigned short, big endian
        g2Alt2  x                 high byte plain,
                                  low byte (b - 128) & 0xFF

    OpenRune routes this through onWorldMapClick(Rights.ADMINISTRATOR).
    We have no rights system, so TELEPORT_ENABLED is the gate — the
    packet is unreachable anyway unless login hands out staffModLevel 2.
    """
    if not TELEPORT_ENABLED:
        return
    if payload is None or len(payload) < 9:
        logger.warning(f"[{session.username}] TELEPORT: short payload "
                       f"({0 if payload is None else len(payload)}B)")
        return

    oculus = struct.unpack(">i", payload[0:4])[0]
    level = (payload[4] - 128) & 0xFF
    z = struct.unpack(">H", payload[5:7])[0]
    x_raw = struct.unpack(">H", payload[7:9])[0]
    x = (x_raw & 0xFF00) | (((x_raw & 0xFF) - 128) & 0xFF)

    dest_level = level if TELEPORT_USE_PACKET_LEVEL else session.cur_level
    if not (0 <= dest_level <= 3):
        logger.warning(f"[{session.username}] TELEPORT: bad level {level}")
        return
    if not (_X_MIN <= x <= _X_MAX and _Z_MIN <= z <= _Z_MAX):
        logger.warning(f"[{session.username}] TELEPORT: ({x},{z}) out of "
                       f"world bounds — ignored")
        return

    # The orb of oculus resends this every ~50 client cycles to keep the
    # camera synced. We never send OCULUS_SYNC, so a non-zero value here
    # is unexpected; either way, a no-op destination is dropped so a
    # repeat can't pin the player in place.
    if (x, z, dest_level) == (session.cur_x, session.cur_z,
                              session.cur_level):
        return
    if oculus != 0:
        logger.debug(f"[{session.username}] TELEPORT: oculus sync "
                     f"{oculus} — treating as a teleport")

    telejump(session, x, z, dest_level)
    mes(session, f"Teleported to ({x}, {z}, level {dest_level}).")
    logger.info(f"[{session.username}] world map teleport → "
                f"({x},{z},L{dest_level})")
