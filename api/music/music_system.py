import random
from enum import IntEnum

from api.config.refs import components, varbits, varps
from api.player_output.output import _flush_varps, _send
from net import interface_output
from net.effect_codecs import midi_song, midi_stop


class MusicMode(IntEnum):
    AREA = 0
    SHUFFLE = 1
    SINGLE = 2


def select_mode(session, mode):
    if mode not in (MusicMode.AREA, MusicMode.SHUFFLE, MusicMode.SINGLE):
        return
    session.music_mode = int(mode)
    session.varps.set_varp(varps.musicplay, mode)
    if mode == MusicMode.AREA:
        session.music_region = _region(session)
        if not session.varps.get_varbit(varbits.dont_update_music_on_playlist_change):
            session.varps.set_varbit(varbits.music_current_playlist, 0)


def _region(session):
    return (session.cur_x >> 6) << 8 | (session.cur_z >> 6)


def _muted(session):
    return not session.varps.get_varp(varps.option_master_volume) or not session.varps.get_varp(varps.option_music)


class MusicSystem:
    def __init__(self, music_defs, region_tracks):
        self.jukebox = music_defs.jukebox
        self._regions = {
            region: tuple(music_defs.by_index[i] for i in indices if 0 <= i < len(music_defs.by_index))
            for region, indices in region_tracks.items()
        }

    def play_track(self, session, slot):
        if not 0 <= slot < len(self.jukebox):
            return
        track = self.jukebox[slot]
        if track.midi_id < 0:
            return
        if session.music_mode == MusicMode.AREA:
            shuffle = session.varps.get_varbit(varbits.use_shuffle_mode_on_manual_music_selection)
            select_mode(session, MusicMode.SHUFFLE if shuffle else MusicMode.SINGLE)
        self._play(session, track)

    def _play(self, session, track):
        if session.music_track and session.music_track.midi_id == track.midi_id:
            return
        fade = 60 if session.music_track else 0
        _send(session, *midi_song(track.midi_id, fade_out_speed=fade, fade_in_delay=fade), "MIDI_SONG_V2")
        self._set_track(session, track)

    def stop(self, session):
        _send(session, *midi_stop(fade_out_delay=0, fade_out_speed=20), "MIDI_SONG_STOP")
        self._set_track(session, None)

    def _set_track(self, session, track):
        text = track.display_name if track else " "
        _send(session, *interface_output.set_text(*components.music_now_playing_text, text), "IF_SETTEXT(now_playing)")
        session.varps.set_varp(varps.music_current_track, track.dbrow_id if track else 0)
        _flush_varps(session)
        session.music_track = track
        session.music_ticks = 0

    def _choose(self, session, tracks):
        current = session.music_track
        choices = [track for track in tracks if track.midi_id >= 0
                   and (current is None or track.midi_id != current.midi_id)]
        if choices:
            self._play(session, random.choice(choices))

    def skip(self, session):
        if session.music_mode == MusicMode.SHUFFLE and not _muted(session):
            self._choose(session, self.jukebox)

    def tick(self, session):
        if _muted(session):
            return
        if session.music_mode == MusicMode.AREA:
            region = _region(session)
            if region != session.music_region or session.music_track is None:
                session.music_region = region
                self._choose(session, self._regions.get(region, ()))
                return
        if session.music_track is None:
            if session.music_mode == MusicMode.SHUFFLE:
                self._choose(session, self.jukebox)
            return
        session.music_ticks += 1
        if 0 < session.music_track.duration < session.music_ticks:
            self.stop(session)
