"""
music_defs.py — music track definitions for the jukebox / music tab.

The music-tab track list is dbtable-driven client-side. When the player
clicks a track row, the client sends IF_SUBOP on the music scrollable
(interface 239, component 9) with `sub` = the music **dbrow id** and
`op` = 1 ("Play"). The server's job is: dbrow id → midi id → MIDI_SONG_V2.

This maps that out from osrs-dumps (already-decoded, no cache dbtable
decoder needed):

  config/dump.dbrow  — every dbrow as `// <id>` + `[name]` + data=...
                       lines. Music rows have table=music and a
                       data=midi,<midi_name> field, plus displayname,
                       duration, and variable (unlock varp index, bitpos).
  symbols/midi.sym   — midi name → numeric midi id (881 tracks).

Result: MusicTrack per dbrow id, with the numeric midi id ready to drop
into MIDI_SONG_V2, plus displayname/duration/unlock info for later
(now-playing text, unlock tracking — not required just to make audio
play).

Usage:
    music = MusicDefs(r"D:\\rsprox-py\\osrs-dumps").load()
    track = music.by_dbrow.get(sub)     # sub from IF_SUBOP
    track.midi_id                        # → feed MIDI_SONG_V2
    track.display_name, track.duration

Why dump.dbrow and not the cache: the cache carries the same data in the
`music` dbtable (config archive), but this server has no dbtable decoder
yet and building one is a much larger job. dump.dbrow is the same data,
already parsed, and the dbrow ids match what the client sends. If a
dbtable decoder gets built later for other systems, this can switch to
it without changing callers.
"""

import logging
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger("rsprox.music")


@dataclass
class MusicTrack:
    dbrow_id: int               # == IF_SUBOP sub value
    name: str                   # symbolic, e.g. "music_rat_boss"
    midi_name: str              # e.g. "ratboss_01"
    midi_id: int                # numeric, for MIDI_SONG_V2 (-1 if unresolved)
    display_name: str = ""      # "Oh Rats!"
    duration: int = 0           # seconds (client uses for auto-advance)
    unlock_varp_index: int = -1 # 1-based index into musicmulti_* varps
    unlock_bitpos: int = -1
    area_id: int = -1           # music area ID (-1 = no area)
    area_default: bool = False  # True if this is the "classic" track for the area


def _load_midi_sym(path):
    """symbols/midi.sym → {"ratboss_01": 777}"""
    names = {}
    if not path.exists():
        logger.warning(f"missing {path}")
        return names
    with open(path, encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2:
                try:
                    names[parts[1]] = int(parts[0])
                except ValueError:
                    pass
    return names


class MusicDefs:
    def __init__(self, dumps_path):
        self.path = Path(dumps_path)
        self.by_dbrow = {}          # {dbrow_id: MusicTrack}
        self.by_midi_id = {}        # {midi_id: MusicTrack}
        self.midi_names = {}        # {midi_name: midi_id}

    def load(self):
        self.midi_names = _load_midi_sym(self.path / "symbols" / "midi.sym")
        self._parse_dbrows(self.path / "config" / "dump.dbrow")
        # Build index list matching db_find(music:hidden, false) order.
        # db_find returns results sorted by dbrow ID; the client's cc_create
        # uses the result index as the component subId, so IF_BUTTONX sub
        # values are indices into this list, NOT dbrow IDs.
        self.by_index = [
            self.by_dbrow[did]
            for did in sorted(self.by_dbrow.keys())
        ]
        self.by_area = {}
        self.by_area_default = {}
        for t in self.by_dbrow.values():
            if t.area_id >= 0 and t.midi_id >= 0:
                self.by_area.setdefault(t.area_id, []).append(t)
                if t.area_default:
                    self.by_area_default[t.area_id] = t
        unresolved = sum(1 for t in self.by_dbrow.values() if t.midi_id < 0)
        logger.info(
            f"MusicDefs: {len(self.by_dbrow)} tracks, "
            f"{len(self.by_index)} indexed, "
            f"{len(self.by_area)} areas "
            f"({len(self.midi_names)} midis in sym"
            + (f", {unresolved} midi names unresolved" if unresolved else "")
            + ")")
        return self

    def _parse_dbrows(self, path):
        if not path.exists():
            logger.warning(f"missing {path}")
            return
        cur_id = None
        cur_name = None
        fields = {}

        def commit():
            if cur_id is None or fields.get("table") != "music":
                return
            midi_name = fields.get("midi", "")
            midi_id = self.midi_names.get(midi_name, -1)
            var_idx, var_bit = -1, -1
            if "variable" in fields:
                bits = fields["variable"].split(",")
                if len(bits) >= 2:
                    try:
                        var_idx, var_bit = int(bits[0]), int(bits[1])
                    except ValueError:
                        pass
            try:
                duration = int(fields.get("duration", "0"))
            except ValueError:
                duration = 0
            area_id = -1
            if "area" in fields:
                try:
                    area_id = int(fields["area"])
                except ValueError:
                    pass
            area_default = "area_default" in fields
            track = MusicTrack(
                dbrow_id=cur_id, name=cur_name or "",
                midi_name=midi_name, midi_id=midi_id,
                display_name=fields.get("displayname", ""),
                duration=duration,
                unlock_varp_index=var_idx, unlock_bitpos=var_bit,
                area_id=area_id, area_default=area_default)
            self.by_dbrow[cur_id] = track
            if midi_id >= 0:
                self.by_midi_id[midi_id] = track

        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.rstrip("\n")
                if line.startswith("// "):
                    commit()
                    try:
                        cur_id = int(line[3:].strip())
                    except ValueError:
                        cur_id = None
                    cur_name = None
                    fields = {}
                    continue
                s = line.strip()
                if not s:
                    continue
                if s.startswith("[") and s.endswith("]"):
                    cur_name = s[1:-1]
                elif s.startswith("table="):
                    fields["table"] = s[6:]
                elif s.startswith("data="):
                    # data=key,value  — value may be quoted and CONTAIN commas
                    # (e.g. data=midi,"scape main default"). 'variable' is the
                    # one field that legitimately has two numeric parts.
                    kv = s[5:]
                    key, _, val = kv.partition(",")
                    if key == "variable":
                        fields["variable"] = val
                    else:
                        # strip surrounding quotes; keep inner spaces/commas
                        if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
                            val = val[1:-1]
                        fields[key] = val
        commit()


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)
    m = MusicDefs(sys.argv[1] if len(sys.argv) > 1 else "osrs-dumps").load()
    for name in ("music_scape_main", "music_rat_boss"):
        t = next((x for x in m.by_dbrow.values() if x.name == name), None)
        if t:
            print(f"{name}: dbrow={t.dbrow_id} midi={t.midi_name}"
                  f"({t.midi_id}) '{t.display_name}' {t.duration}s "
                  f"unlock=varp[{t.unlock_varp_index}]bit{t.unlock_bitpos}")
    print(f"total playable (midi resolved): "
          f"{sum(1 for t in m.by_dbrow.values() if t.midi_id >= 0)}")
