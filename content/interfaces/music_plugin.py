from functools import partial

from api.config.refs import components, interfaces
from api.music.music_system import MusicMode, select_mode
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import if_set_events, mes
from api.script.script_dsl import on_if_open_id, on_overlay_button
from engine.events.event_bus import PluginScript


def _choose_mode(mode, session):
    select_mode(session, mode)
    mes(session, f"You are now using the {mode.name.lower()} music mode.")


class MusicPlugin(PluginScript):
    def startup(self, bus, server):
        music = server.music

        def open_tab(session, send):
            if music.jukebox:
                ops = IfEvent.Op1 | IfEvent.Op2 | IfEvent.Op3 | IfEvent.Op4 | IfEvent.Op5
                if_set_events(session, components.music_jukebox, 0, len(music.jukebox) - 1, ops, send=send)

        on_if_open_id(bus, interfaces.music, open_tab)
        on_overlay_button(bus, components.music_jukebox, music.play_track, dynamic=True)
        on_overlay_button(bus, components.music_skip, music.skip)
        on_overlay_button(bus, components.music_area, partial(_choose_mode, MusicMode.AREA))
        on_overlay_button(bus, components.music_shuffle, partial(_choose_mode, MusicMode.SHUFFLE))
        on_overlay_button(bus, components.music_single, partial(_choose_mode, MusicMode.SINGLE))
