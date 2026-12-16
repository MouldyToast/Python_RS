"""
content/interfaces/xp_orb.py — XP orb toggle + Configure XP Drops modal.

Live-capture verified: the orb Show/Hide left-click (op1) toggles
varbit 4702 AND the server opens/closes interface 122 (xp_drops) on
slot 161:9.

Interface 122 is opened at login via gameframe_loader (same buffered
_send path as every other overlay). The toggle handler closes it on
Hide and reopens it on Show. The on_login hook only sets the varbit —
it MUST NOT call output._send because send_login_packets buffers all
packets and flushes them after returning; a direct session.writer.write
during the bus.publish_unbound("player_login") call would hit the wire
before the buffer, desynchronizing the ISAAC cipher.

Orb right-click "Setup" (op2): opens xpdrops_setup (137) into
mainmodal. Save/Cancel close it.
"""

import logging

from engine.plugin.scripts.plugin_script import PluginScript
from api.script.script_dsl import on_if_button_id, on_player_login
from api.config.refs import components, interfaces, varbits as refs_varbits
from api.player_output.ui_api import (
    if_open_main_modal, if_close_sub, if_open_overlay,
)

logger = logging.getLogger("rsprox.tabs")

IFACE_XPDROPS        = interfaces.xp_drops           # 122
IFACE_XPDROPS_SETUP  = interfaces.xpdrops_setup       # 137
XPDROPS_TARGET       = components.toplevel_osrs_stretch_xp_drops  # (161, 9)


def _open_xpdrops(session):
    """Open interface 122 as overlay on 161:9."""
    if_open_overlay(session, IFACE_XPDROPS, XPDROPS_TARGET)


def _close_xpdrops(session):
    """Close whatever sits on 161:9 (i.e. interface 122)."""
    if_close_sub(session, XPDROPS_TARGET, "xp_drops")


class XpOrbPlugin(PluginScript):
    def startup(self, context):
        bus = context.event_bus
        vb_enabled = refs_varbits.xpdrops_enabled
        mainmodal = components.toplevel_osrs_stretch_mainmodal

        # --- orb button handler (op1 = toggle, op2 = setup) ----------
        orb = components.orbs_xp_drops
        if orb and vb_enabled is not None:
            def xp_orb(session, op, sub=-1, **_):
                if op == 2 and mainmodal:
                    if_open_main_modal(session, IFACE_XPDROPS_SETUP)
                    logger.info(f"[{session.username}] XP drops setup opened")
                    return
                cur = session.varps.get_varbit(vb_enabled)
                new_val = 0 if cur else 1
                session.varps.set_varbit(vb_enabled, new_val)
                if new_val:
                    _open_xpdrops(session)
                else:
                    _close_xpdrops(session)
                logger.info(f"[{session.username}] XP drops → "
                            f"{'shown' if new_val else 'hidden'}")
            on_if_button_id(bus, orb[0], orb[1], xp_orb)

        # --- setup modal save/cancel ---------------------------------
        for comp in (components.xpdrops_setup_save,
                     components.xpdrops_setup_cancel):
            def close_setup(session, op, sub=-1, **_):
                if_close_sub(session, mainmodal, "xpdrops_setup")
            on_if_button_id(bus, *comp, close_setup)

        # --- login: set varbit only (122 opened by gameframe_loader) --
        def on_login(session, **_):
            # Default new accounts to enabled (varbit 4702 = 1).
            # 122 is already open from gameframe_loader's overlay list.
            # Do NOT call _open_xpdrops here — output._send bypasses the
            # login packet buffer and desynchronizes the ISAAC cipher.
            if not session.varps.get_varbit(vb_enabled):
                session.varps.set_varbit(vb_enabled, 1)
        on_player_login(bus, on_login)