import logging
from functools import partial

from api.config import refs
from engine.events.event_bus import PluginScript
from engine.game.movement import telejump
from api.script.script_dsl import on_if_button_id, on_if_close_id, on_overlay_button, on_player_login
from api.config.refs import components, interfaces, varbits as refs_varbits
from api.player_output.ui_api import (
    if_open_overlay, if_close_overlay, run_client_script, mes,
)
from content.interfaces.gameframe import move_gameframe
from api.player_output.output import _synth_sound
from net.protocol import register_world_map_handler

logger = logging.getLogger("rsprox.worldmap")


CS2_WORLDMAP_TRANSMITDATA = refs.client_scripts.worldmap_transmitdata

SYNTH_WORLDMAP_CLICK = 2266

# Null coord in CS2 is -1. clue/gravestone markers are unimplemented.
COORD_NULL = -1

# Gameframe hosting the fullscreen map.
TOPLEVEL_DISPLAY = interfaces.toplevel_display

# Orb interface swapped in when the minimap is minimised (op4).
IFACE_ORBS = refs.interfaces.orbs
IFACE_ORBS_NOMAP = refs.interfaces.orbs_nomap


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
    packed = pack_coord(session.cur_x, session.cur_z, session.cur_level)
    run_client_script(session, CS2_WORLDMAP_TRANSMITDATA,
                      packed, COORD_NULL, COORD_NULL)
    session._worldmap_marker = (session.cur_x, session.cur_z,
                                session.cur_level)


def is_open(session):
    return session.ui.contains_overlay(interfaces.worldmap)


def open_floating(session):
    if not is_open(session):
        _send_map_markers(session)
        if_open_overlay(session, interfaces.worldmap)


def open_fullscreen(session):
    if is_open(session):
        return
    previous = session.current_toplevel
    if move_gameframe(session, TOPLEVEL_DISPLAY):
        session._worldmap_prev_toplevel = previous
    open_floating(session)


def _map_closed(session):
    session._worldmap_marker = None
    previous = getattr(session, "_worldmap_prev_toplevel", None)
    if previous is not None:
        session._worldmap_prev_toplevel = None
        move_gameframe(session, previous)


class WorldMapPlugin(PluginScript):
    def startup(self, bus, server):

        def orb_click(session, op, sub=-1, *, group):
            if not session.ui.contains_overlay(group):
                return
            if sub != -1 or op not in (1, 2, 3, 4) or not getattr(session, "logged_in", True):
                return
            _synth_sound(session, SYNTH_WORLDMAP_CLICK)
            if op == 4:
                _toggle_minimap(session)
            elif is_open(session):
                if_close_overlay(session, interfaces.worldmap)
            elif op == 3:
                open_fullscreen(session)
            else:
                open_floating(session)

        for comp in (components.orbs_worldmap, components.orbs_nomap_worldmap):
            on_if_button_id(bus, *comp, partial(orb_click, group=comp[0]))

        def close_click(session):
            _synth_sound(session, SYNTH_WORLDMAP_CLICK)
            if_close_overlay(session, interfaces.worldmap)

        def key_toggle(session):
            key = refs_varbits.worldmap_disable_key
            session.varps.set_varbit(key, 1 - session.varps.get_varbit(key))

        on_overlay_button(bus, components.worldmap_close, close_click)
        on_overlay_button(bus, components.worldmap_esckey, close_click)
        on_overlay_button(bus, components.worldmap_key_toggle, key_toggle)
        on_if_close_id(bus, interfaces.worldmap, _map_closed)

        register_world_map_handler(server.packet_registry, "CLICKWORLDMAP", _handle_click_worldmap)
        register_world_map_handler(server.packet_registry, "TELEPORT", _handle_teleport)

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
            session._worldmap_prev_toplevel = None
            session._worldmap_marker = None
            session.varps.set_varbit(refs_varbits.minimap_toggle, 0)

        on_player_login(bus, login)

        logger.info("WorldMapPlugin: orb ops 1-4, close/esckey, legend "
                    "toggle, CLICKWORLDMAP and TELEPORT registered")


def _toggle_minimap(session):
    minimised = session.ui.contains_overlay(IFACE_ORBS_NOMAP)
    group = IFACE_ORBS if minimised else IFACE_ORBS_NOMAP
    if_open_overlay(session, group, components.toplevel_osrs_stretch_orbs)
    session.varps.set_varbit(refs_varbits.minimap_toggle, int(not minimised))


def _handle_click_worldmap(session, message, players=None):
    if not TELEPORT_ENABLED:
        return
    if message is None:
        logger.warning("[%s] CLICKWORLDMAP: short payload", session.username)
        return

    x, z, level = message.x, message.z, message.level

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
    logger.info(f"[{session.username}] CLICKWORLDMAP → "
                f"({x},{z},L{level})")


def _handle_teleport(session, message, players=None):
    if not TELEPORT_ENABLED:
        return
    if message is None:
        logger.warning("[%s] TELEPORT: short payload", session.username)
        return

    x, z, level = message.x, message.z, message.level
    oculus = message.oculus_sync_value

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
    logger.info(f"[{session.username}] TELEPORT → "
                f"({x},{z},L{dest_level})")
