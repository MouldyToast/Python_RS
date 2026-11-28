"""
content/settings_plugin.py — run toggle + door/gate handlers.

Migrates from:
  component_names.py: _toggle_run → BUTTON_HANDLERS[(160,28)] + [(116,30)]
  game_server.py: register_generic("loc", "open/close", handle_door_*)

OpenRune equivalent: content/interfaces/settings-side/ + content/generic/generic-locs/
"""

import logging

from engine.events.event_bus import PluginScript
from api.script.script_dsl import on_if_button_id, on_op_loc_generic
from api.config.refs import components

logger = logging.getLogger("rsprox.settings")


class SettingsPlugin(PluginScript):
    def startup(self, bus, server):
        # ── Run toggle ─────────────────────────────────────────
        # Two buttons, same action: orbs:runbutton (160:28) and
        # settings_side:runmode (116:30).
        # Replaces: BUTTON_HANDLERS[(160,28)] = _toggle_run
        #           BUTTON_HANDLERS[(116,30)] = _toggle_run

        def toggle_run(session, op, sub=-1, **_):
            from engine.game.movement import _sync_run_varp
            session.running = not session.running
            _sync_run_varp(session)
            session.player_info_state.set_move_speed(
                2 if session.running else 1)
            logger.info(
                f"[{session.username}] Run toggled → "
                f"{'RUN' if session.running else 'WALK'}")

        on_if_button_id(bus, *components.orbs_runbutton, toggle_run)
        on_if_button_id(bus, *components.settings_side_runmode, toggle_run)

        # Door/gate open/close registration lives in
        # content/generic/locs/doors.py (DoorPairScript) as of the
        # transition system v2 split.