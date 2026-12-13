"""
content/music_plugin.py — music tab jukebox / skip / mode buttons.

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
import random

from api.config import refs
from engine.events.event_bus import PluginScript
from api.script.script_dsl import on_if_button_id
from api.config.refs import components, interfaces
from net.protocol_defs_r243 import ServerProt as ServerProt243
from api.player_output.interfaces import build_if_set_text
from api.player_output.output import (
    _build_midi_song_stop, _build_midi_song_v2,
)

logger = logging.getLogger("rsprox.music")

# music interface + children (osrs-dumps component.sym)
MUSIC_INTERFACE = interfaces.music   # still used in the startup log line


class MusicSystem:
    """Music playback engine — the seven GameServer._music* methods,
    moved verbatim (Phase 4 of the game_server decomposition; the plan
    routes them here with the plugin, not into a tick processor).
    Attribute names (music_defs, _region_tracks) and method names are
    preserved so the bodies are byte-identical and the plugin's
    existing call shape barely changes (server.X -> server.music.X).
    GameServer constructs one as `self.music`; PlayerMainProcess calls
    _music_tick/_music_play_region per tick."""

    def __init__(self, music_defs, region_tracks):
        self.music_defs = music_defs
        self._region_tracks = region_tracks

    def _play_music_track(self, session, sub_index):
        """Look up a music track by jukebox index and send MIDI_SONG_V2."""
        if sub_index < 0 or sub_index >= len(self.music_defs.by_index):
            logger.info(f"[{session.username}]   -> music: index {sub_index} out of range")
            return
        track = self.music_defs.by_index[sub_index]
        if track is None:
            logger.info(f"[{session.username}]   -> music: no track at index {sub_index}")
            return
        if track.midi_id < 0:
            logger.info(f"[{session.username}]   -> music: '{track.display_name}' has no midi id")
            return
        self._send_music(session, track)

    def _send_music(self, session, track):
        """Send MIDI_SONG_V2 + update now-playing text, varp, and session state."""
        if session.music_track and session.music_track.midi_id == track.midi_id:
            return
        fade_speed = 60 if session.music_track else 0
        payload = _build_midi_song_v2(
            track.midi_id, fade_out_speed=fade_speed, fade_in_delay=fade_speed)
        pkt = session.packet_writer.send_raw(
            ServerProt243.MIDI_SONG_V2, payload, context="MIDI_SONG_V2")
        session.writer.write(pkt)
        text_payload = build_if_set_text(239, 4, track.display_name)
        pkt2 = session.packet_writer.send_raw(
            ServerProt243.IF_SETTEXT, text_payload, context="IF_SETTEXT(now_playing)")
        session.writer.write(pkt2)
        session.varps.set_varp(refs.varps.music_current_track, track.dbrow_id)
        for prot, varp_payload, desc in session.varps.flush_changed():
            vpkt = session.packet_writer.send_raw(prot, varp_payload, context=desc)
            session.writer.write(vpkt)
        session.music_track = track
        session.music_ticks = 0
        logger.info(f"[{session.username}]   -> playing '{track.display_name}' "
                    f"(midi {track.midi_id}, dur {track.duration}t, mode {session.music_mode})")

    def _stop_music(self, session):
        """Stop music. Send MIDI_SONG_STOP, clear state."""
        session.music_track = None
        session.music_ticks = 0
        payload = _build_midi_song_stop(fade_out_delay=0, fade_out_speed=20)
        pkt = session.packet_writer.send_raw(
            ServerProt243.MIDI_SONG_STOP, payload, context="MIDI_SONG_STOP")
        session.writer.write(pkt)
        text_payload = build_if_set_text(239, 4, " ")
        pkt2 = session.packet_writer.send_raw(
            ServerProt243.IF_SETTEXT, text_payload, context="IF_SETTEXT(now_playing_clear)")
        session.writer.write(pkt2)
        session.varps.set_varp(refs.varps.music_current_track, 0)
        for prot, varp_payload, desc in session.varps.flush_changed():
            vpkt = session.packet_writer.send_raw(prot, varp_payload, context=desc)
            session.writer.write(vpkt)

    def _music_play_random(self, session):
        """Pick a random playable track (exclude current)."""
        playable = [t for t in self.music_defs.by_index
                    if t.midi_id >= 0 and t != session.music_track]
        if playable:
            self._send_music(session, random.choice(playable))

    def _music_play_region(self, session):
        """Play a track for the player's current region."""
        region_id = (session.cur_x >> 6) << 8 | (session.cur_z >> 6)
        indices = self._region_tracks.get(region_id, [])
        if not indices:
            return
        # Pick a track from the region (exclude current)
        candidates = []
        for idx in indices:
            if idx < len(self.music_defs.by_index):
                t = self.music_defs.by_index[idx]
                if t and t.midi_id >= 0 and t != session.music_track:
                    candidates.append(t)
        if not candidates:
            # All candidates are the current track — keep playing
            return
        self._send_music(session, random.choice(candidates))

    def _music_skip(self, session):
        """Mode-aware skip."""
        if session.music_mode == 2:
            self._stop_music(session)
        elif session.music_mode == 1:
            self._music_play_random(session)
        elif session.music_mode == 0:
            self._music_play_region(session)

    def _music_tick(self, session):
        """Called every tick. Auto-advance when track ends."""
        if not session.music_track:
            return
        session.music_ticks += 1
        if session.music_track.duration > 0 and session.music_ticks > session.music_track.duration:
            self._stop_music(session)
            if session.music_mode == 1:
                self._music_play_random(session)
            elif session.music_mode == 0:
                self._music_play_region(session)


class MusicPlugin(PluginScript):
    def startup(self, bus, server):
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
