"""
content/interfaces/logout_tab.py — logout button + world switcher.

OpenRune equivalent: content/interfaces/logout-tab/ (LogoutTabScript).

LOGOUT (no payload) tells the client to return to the
login screen and the logout process saves and removes the session. World switcher
opens worldswitcher (69) into the sidemodal as a Modal — OpenRune
ifOpenSide.
"""

import logging

from engine.events.event_bus import PluginScript
from api.script.script_dsl import on_if_button_id
from api.config.refs import components, interfaces
from api.player_output.ui_api import _send_now, if_close_sub, if_open_side, mes
from net.session_codecs import logout

logger = logging.getLogger("rsprox.tabs")

IFACE_WORLDSWITCHER = interfaces.worldswitcher
LOGOUT_COMBAT_TICKS = 16  # TSPS Player.LOGOUT_COMBAT_TICKS


class LogoutTabPlugin(PluginScript):
    def startup(self, bus, server):
        loader = getattr(server, "dumps_loader", None)
        if loader is None:
            logger.warning("logout_tab: no dumps_loader — disabled")
            return
        sidemodal = components.toplevel_osrs_stretch_sidemodal

        def do_logout(session, op, sub=-1, **_):
            if op != 1 or sub != -1:
                return
            last_combat = session.combat.last_combat
            if last_combat > 0 and server.tick - last_combat < LOGOUT_COMBAT_TICKS:
                mes(session, "You can't log out until 10 seconds after the end of combat.")
                return
            _send_now(session, *logout(), "LOGOUT")
            server.logout_process.queue_logout(session, reason="logout")
            logger.info(f"[{session.username}] logout requested")

        comp = components.logout_logout
        if comp:
            on_if_button_id(bus, comp[0], comp[1], do_logout)

        # The world switcher panel has its own small logout button too.
        comp = components.worldswitcher_logout
        if comp:
            on_if_button_id(bus, comp[0], comp[1], do_logout)

        comp = components.logout_world_switcher
        if comp and sidemodal:
            def world_switcher(session, op, sub=-1, **_):
                if_open_side(session, IFACE_WORLDSWITCHER)
                logger.info(f"[{session.username}] world switcher opened")
            on_if_button_id(bus, comp[0], comp[1], world_switcher)

        # World switcher X — a custom close button (sends IF_BUTTON,
        # not the steelborder if_close/CLOSE_MODAL path).
        comp = components.worldswitcher_close
        if comp and sidemodal:
            def close_world_switcher(session, op, sub=-1, **_):
                if IFACE_WORLDSWITCHER in getattr(session, "open_modal_ifaces", ()):
                    if_close_sub(session, sidemodal, "worldswitcher")
            on_if_button_id(bus, comp[0], comp[1], close_world_switcher)
