"""
content/interfaces/music_plugin.py — music tab jukebox / skip / mode buttons.

Phase 5 of the event-bus migration (see event_bus_handoff_v1.md).
Migrates the inline IF_BUTTONX music handling out of
game_server.py handle_packet (the `if info['interface_id'] == 239 ...`
elif chain that ran after _handle_if_button):

  239:11 music:jukebox  op1 → Gameserver.music._play_music_track(session, sub)
  239:17 music:skip     op1 → Gameserver.music._music_skip(session)
  239:14 music:area          → session.music_mode = 0
  239:15 music:shuffle       → session.music_mode = 1
  239:16 music:single        → session.music_mode = 2

Component names from osrs-dumps symbols/component.sym (239:N music:*).
The jukebox rows are dynamic cc children created by CS2 script9290 —
the server IF_SETEVENTS for 239:11 subs 0..4095 stays in
send_login_packets (data, not dispatch).

Behavioral notes (exact parity with the removed inline code):
  * Play and Skip act only on op == 1 — same `op == 1` guard the
    inline chain had. Other ops on those components are consumed by
    the bus handler and do nothing (previously they fell through the
    elif chain and did nothing).
  * The mode buttons had NO op guard inline; none here either.
  * `sub` for a plain IF_BUTTON arrives as -1 — _play_music_track's
    own `sub_index < 0` range guard rejects it, same net effect as
    before (the inline code only lived in the IF_BUTTONX branch).
  * The plugin captures `server` at startup and calls its private
    music methods at click time — music_defs loads AFTER
    load_plugins in GameServer.__init__, which is fine because
    nothing here touches server.music_defs until a click arrives.

Handler kwargs convention: if_button → session=, op=, sub=;
all handlers absorb extras with **_.
"""

import logging

from engine.plugin.scripts.plugin_script import PluginScript
from api.script.script_dsl import on_if_button_id
from api.config.refs import components, interfaces

logger = logging.getLogger("rsprox.music")

# music interface + children (osrs-dumps component.sym)
MUSIC_INTERFACE = interfaces.music   # still used in the startup log line


class MusicPlugin(PluginScript):
    def startup(self, context, server):
        bus = context.event_bus
        def play(session, op, sub=-1, **_):
            if op == 1:
                server.music._play_music_track(session, sub)

        on_if_button_id(bus, *components.music_jukebox, play)

        def skip(session, op, sub=-1, **_):
            if op == 1:
                server.music._music_skip(session)

        on_if_button_id(bus, *components.music_skip, skip)

        def make_mode(value, label):
            def mode(session, op, sub=-1, **_):
                session.music_mode = value
                logger.info(f"[{session.username}] Music mode → "
                            f"{label} ({value})")
            return mode

        on_if_button_id(bus, *components.music_area, make_mode(0, "Area"))
        on_if_button_id(bus, *components.music_shuffle,
                        make_mode(1, "Shuffle"))
        on_if_button_id(bus, *components.music_single,
                        make_mode(2, "Single"))

        logger.info("music plugin: jukebox/skip/mode buttons on bus "
                    f"(iface {MUSIC_INTERFACE})")
