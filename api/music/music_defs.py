import json
import logging
from dataclasses import dataclass
from pathlib import Path

from api.cache.db_repository import read_db_table
from api.parsers.dumps_loader import DumpsLoader

logger = logging.getLogger("rsprox.music")


@dataclass(frozen=True, slots=True)
class MusicTrack:
    dbrow_id: int
    name: str                   # symbolic, e.g. "music_rat_boss"
    midi_name: str              # e.g. "ratboss_01"
    midi_id: int                # numeric, for MIDI_SONG_V2 (-1 if absent)
    display_name: str = ""      # "Oh Rats!"
    duration: int = 0
    hidden: bool = False
    unlock_varp_index: int = -1 # 1-based index into musicmulti_* varps
    unlock_bitpos: int = -1
    area_id: int = -1           # music area ID (-1 = no area)
    area_default: bool = False  # True if this is the "classic" track for the area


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

    def load(self, db, *, symbols=None):
        table = read_db_table(db, 44, {
            1: (36,), 3: (0,), 4: (11,), 5: (0, 0), 7: (0,), 8: (0,), 9: (1,),
        })
        if symbols is None:
            symbols = DumpsLoader(self.path).load_db_symbols()
        by_dbrow = {}
        by_midi_id = {}
        by_area = {}
        by_area_default = {}
        for row_id, row in table.rows.items():
            midi = table.scalar(row_id, 4, optional=True)
            if midi is None:
                midi = -1
            if row_id not in symbols.dbrow_ids:
                raise ValueError(f"Music row {row_id}: missing dbrow.sym entry")
            if midi >= 0 and midi not in symbols.midi_ids:
                raise ValueError(f"Music row {row_id}: missing midi.sym entry for {midi}")
            variable = table.field(row_id, 5).values
            if len(variable) > 1:
                raise ValueError(f"Music row {row_id}: expected one unlock pair")
            index, bit = variable[0] if variable else (-1, -1)
            areas = table.field(row_id, 7).values
            # Retain the last repeated area and the presence of column 8, even for zero.
            track = MusicTrack(
                dbrow_id=row_id, name=symbols.dbrow_ids[row_id],
                midi_name=symbols.midi_ids[midi] if midi >= 0 else "",
                midi_id=midi,
                display_name=table.scalar(row_id, 1, optional=True) or "",
                duration=table.scalar(row_id, 3, optional=True) or 0,
                hidden=bool(table.scalar(row_id, 9, optional=True)),
                unlock_varp_index=index, unlock_bitpos=bit,
                area_id=areas[-1][0] if areas else -1,
                area_default=8 in row.columns,
            )
            by_dbrow[row_id] = track
            if track.midi_id >= 0:
                by_midi_id[track.midi_id] = track
                if track.area_id >= 0:
                    by_area.setdefault(track.area_id, []).append(track)
                    if track.area_default:
                        by_area_default[track.area_id] = track

        # Region indices include hidden records. CS2 9290 assigns slots after filtering.
        self.by_dbrow = by_dbrow
        self.by_midi_id = by_midi_id
        self.midi_names = symbols.midi_names
        self.by_index = tuple(by_dbrow[key] for key in sorted(by_dbrow))
        self.jukebox = tuple(track for track in self.by_index if not track.hidden)
        self.by_area = by_area
        self.by_area_default = by_area_default
        logger.info("MusicDefs: %d tracks, %d visible, %d areas, %d MIDI symbols",
                    len(by_dbrow), len(self.jukebox), len(by_area), len(self.midi_names))
        return self


if __name__ == "__main__":
    import os
    import sys
    from contextlib import closing

    from api.cache.cache_store import CacheStore
    from api.cache.db_repository import DbRepository
    from config import default_cache_dir, resolve_dumps_path

    logging.basicConfig(level=logging.INFO)
    root = sys.argv[1] if len(sys.argv) > 1 else resolve_dumps_path()
    with closing(CacheStore(Path(os.environ.get("OSRS_CACHE_2796") or default_cache_dir()))) as cache:
        m = MusicDefs(root).load(DbRepository(cache))
    for name in ("music_scape_main", "music_rat_boss"):
        t = next((x for x in m.by_dbrow.values() if x.name == name), None)
        if t:
            print(f"{name}: dbrow={t.dbrow_id} midi={t.midi_name}"
                  f"({t.midi_id}) '{t.display_name}' {t.duration} ticks "
                  f"unlock=varp[{t.unlock_varp_index}]bit{t.unlock_bitpos}")
    print(f"total playable (midi resolved): "
          f"{sum(1 for t in m.by_dbrow.values() if t.midi_id >= 0)}")
