"""Shared music playback, region selection and tick service."""

import logging
import random

from api.config import refs
from api.player_output.output import _flush_varps, _send
from net import interface_output
from net.effect_codecs import midi_song, midi_stop

logger = logging.getLogger("rsprox.music")


class MusicSystem:
    """Music playback engine — the seven GameServer._music* methods,
    owned by the shared music API rather than the music-tab plugin.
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
        packet = midi_song(
            track.midi_id, fade_out_speed=fade_speed, fade_in_delay=fade_speed)
        _send(session, *packet, "MIDI_SONG_V2")
        text_packet = interface_output.set_text(239, 4, track.display_name)
        _send(session, *text_packet, "IF_SETTEXT(now_playing)")
        session.varps.set_varp(refs.varps.music_current_track, track.dbrow_id)
        _flush_varps(session)
        session.music_track = track
        session.music_ticks = 0
        logger.info(f"[{session.username}]   -> playing '{track.display_name}' "
                    f"(midi {track.midi_id}, dur {track.duration}t, mode {session.music_mode})")

    def _stop_music(self, session):
        """Stop music. Send MIDI_SONG_STOP, clear state."""
        session.music_track = None
        session.music_ticks = 0
        packet = midi_stop(fade_out_delay=0, fade_out_speed=20)
        _send(session, *packet, "MIDI_SONG_STOP")
        text_packet = interface_output.set_text(239, 4, " ")
        _send(session, *text_packet, "IF_SETTEXT(now_playing_clear)")
        session.varps.set_varp(refs.varps.music_current_track, 0)
        _flush_varps(session)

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
