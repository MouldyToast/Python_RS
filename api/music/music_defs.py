import json
import logging
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger("rsprox.music")


@dataclass(frozen=True)
class MusicTrack:
    dbrow_id: int
    name: str                   # symbolic, e.g. "music_rat_boss"
    midi_name: str              # e.g. "ratboss_01"
    midi_id: int                # numeric, for MIDI_SONG_V2 (-1 if unresolved)
    display_name: str = ""      # "Oh Rats!"
    duration: int = 0
    hidden: bool = False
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


def load_music_regions(paths):
    # music_regions.json derives from GregHib/void music_tracks.toml.
    for path in paths:
        if path.is_file():
            with path.open(encoding="utf-8") as source:
                return {int(region): indices for region, indices in json.load(source).items()}
    logger.warning("music_regions.json not found — area music disabled")
    return {}


class MusicDefs:
    def __init__(self, dumps_path):
        self.path = Path(dumps_path)
        self.by_dbrow = {}          # {dbrow_id: MusicTrack}
        self.by_midi_id = {}        # {midi_id: MusicTrack}
        self.midi_names = {}        # {midi_name: midi_id}

    def load(self):
        self.midi_names = _load_midi_sym(self.path / "symbols" / "midi.sym")
        self._parse_dbrows(self.path / "config" / "dump.dbrow")
        # Region indices include hidden records. CS2 9290 assigns slots after filtering.
        self.by_index = tuple(self.by_dbrow[key] for key in sorted(self.by_dbrow))
        self.jukebox = tuple(track for track in self.by_index if not track.hidden)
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
                duration=duration, hidden=fields.get("hidden") == "true",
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
                  f"({t.midi_id}) '{t.display_name}' {t.duration} ticks "
                  f"unlock=varp[{t.unlock_varp_index}]bit{t.unlock_bitpos}")
    print(f"total playable (midi resolved): "
          f"{sum(1 for t in m.by_dbrow.values() if t.midi_id >= 0)}")
