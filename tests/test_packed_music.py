"""Packed music projections, symbol lifetime and offline comparison."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from weakref import ref

from api.cache.db_repository import DbColumn, DbRepository, DbRow
from api.music.music_defs import MusicDefs, MusicTrack, load_music_regions
from api.music.music_system import MusicSystem
from api.parsers.dumps_loader import DumpsLoader
from api.parsers.sym_resolve import _resolve_id, _sym, read_symbol_maps
from engine.process.player_login_process import MUSICMULTI_VARPS
from tests.fixtures import DUMPS, offline_music, packed_database
from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE


class PackedMusicTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        symbols = self.root / "symbols"
        symbols.mkdir()
        self.rows = symbols / "dbrow.sym"
        self.rows.write_text("7\told\n7\ttrack\n3\tother\n9\tunused\n")
        self.midi = symbols / "midi.sym"
        self.midi.write_text("0\talias\n0\tname\n2\tunused\n")
        self.db = object.__new__(DbRepository)
        self.db.cache_dir = self.root
        self.db.tables = {44: {
            1: DbColumn((36,)), 3: DbColumn((0,)), 4: DbColumn((11,)),
            5: DbColumn((0, 0), ((-1, -1),)), 7: DbColumn((0,)),
            8: DbColumn((0,)), 9: DbColumn((1,), ((0,),)),
        }}
        self.columns = {4: DbColumn((11,), ((0,),)), 7: DbColumn((0,), ((4,), (0,))),
                        8: DbColumn((0,), ((0,),)), 9: DbColumn((1,), ((1,),))}
        self.db._rows_by_table = {44: (DbRow(7, 44, self.columns), DbRow(3, 44, {}))}

    def test_optional_fields_aliases_order_and_release_without_config(self):
        symbols = DumpsLoader(self.root).load_db_symbols()
        server = SimpleNamespace(dumps_loader=symbols)
        music = MusicDefs(self.root).load(self.db, symbols=symbols)
        self.assertEqual(_sym(server, "dbrow.sym"), ({"old": 7, "track": 7, "other": 3, "unused": 9},
                                                    {7: "track", 3: "other", 9: "unused"}))
        self.assertIs(_sym(server, "midi.sym")[0], music.midi_names)
        self.assertEqual(music.midi_names, {"alias": 0, "name": 0, "unused": 2})
        self.assertEqual([_resolve_id(server, "midi.sym", key, "track")
                          for key in ("alias", "name", "unused", "17")], [0, 0, 2, 17])
        hidden = MusicTrack(7, "track", "name", 0, hidden=True, area_id=0, area_default=True)
        other = MusicTrack(3, "other", "", -1)
        self.assertEqual(music.by_index, (other, hidden))
        self.assertEqual(music.jukebox, (other,))
        self.assertEqual(music.by_area, {0: [hidden]})
        self.assertEqual(music.by_area_default, {0: hidden})
        self.assertEqual(music.by_midi_id, {0: hidden})
        owner = ref(self.db)
        del self.db
        self.assertIsNone(owner())

    def test_repeated_ids_and_defaults_keep_last_row_in_source_order(self):
        self.db._rows_by_table[44] = (DbRow(7, 44, self.columns), DbRow(3, 44, self.columns))
        music = MusicDefs(self.root).load(self.db)
        self.assertEqual([t.dbrow_id for t in music.by_area[0]], [7, 3])
        self.assertEqual(music.by_area_default[0].dbrow_id, 3)
        self.assertEqual(music.by_midi_id[0].dbrow_id, 3)
        self.assertEqual(music.jukebox, ())

    def test_fresh_symbols_and_failed_reload_preserve_previous_tracks(self):
        music = MusicDefs(self.root).load(self.db)
        previous = music.by_index
        for text, message in (("1\tother\n", "missing midi.sym"), ("x\tt\n", "Malformed"),
                              ("0\tt\n1\tt\n", "Conflicting"), ("", "Empty")):
            self.midi.write_text(text)
            with self.assertRaisesRegex(ValueError, message):
                music.load(self.db)
            self.assertIs(music.by_index, previous)
        self.midi.write_text("0\tfresh\n")
        self.rows.write_text("3\tother\n")
        with self.assertRaisesRegex(ValueError, "missing dbrow.sym"):
            music.load(self.db)
        self.rows.write_text("7\tnew\n3\tother\n")
        music.load(self.db)
        self.assertEqual((music.by_dbrow[7].name, music.by_dbrow[7].midi_name), ("new", "fresh"))
        self.assertEqual(previous[1].midi_name, "name")
        self.midi.unlink()
        with self.assertRaises(FileNotFoundError):
            music.load(self.db)

    def test_bad_tuple_or_schema_fails_with_context(self):
        self.columns[5] = DbColumn((0, 0), ((1, 2), (2, 3)))
        with self.assertRaisesRegex(ValueError, "row 7.*unlock pair"):
            MusicDefs(self.root).load(self.db)
        self.db.tables[44][4] = DbColumn((0,))
        with self.assertRaisesRegex(ValueError, "table 44, column 4"):
            MusicDefs(self.root).load(self.db)


@unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
class MusicPopulationTests(unittest.TestCase):
    def test_every_track_index_region_and_unlock(self):
        expected = offline_music()
        actual = MusicDefs(DUMPS).load(packed_database(TEST_CACHE))
        self.assertEqual(len(actual.by_index), 893)
        self.assertEqual(list(actual.by_dbrow.items()), list(expected.by_dbrow.items()))
        self.assertEqual(actual.midi_names, expected.midi_names)
        self.assertEqual(actual.jukebox, expected.jukebox)
        self.assertEqual(actual.by_index, expected.by_index)
        self.assertEqual(actual.by_midi_id, {t.midi_id: t for t in expected.by_index})
        areas = {}
        for t in expected.by_index:
            if t.area_id >= 0:
                areas.setdefault(t.area_id, []).append(t)
        self.assertEqual(actual.by_area, areas)
        self.assertEqual(actual.by_area_default, {t.area_id: t for t in expected.by_index
                                                  if t.area_id >= 0 and t.area_default})
        regions = load_music_regions([DUMPS.parent / "music_regions.json"])
        self.assertEqual((len(regions), sum(map(len, regions.values()))), (602, 633))
        # These server-authored slots are beyond the 243 table. Preserve empty regions.
        missing = {17751: [929], 10637: [932], 17235: [939], 17237: [940, 941], 18006: [943],
                   18007: [945], 11354: [953], 11098: [953], 11610: [953], 10841: [954],
                   8792: [963], 7771: [965], 6747: [969], 6235: [969]}
        self.assertEqual({k: slots for k, slots in regions.items()
                          if any(i < 0 or i >= 893 for i in slots)}, missing)
        resolved = MusicSystem(actual, regions)._regions
        self.assertEqual(sum(map(len, resolved.values())), 618)
        self.assertEqual(resolved, {k: () if k in missing else tuple(expected.by_index[i] for i in slots)
                                    for k, slots in regions.items()})
        varps, _ = read_symbol_maps(DUMPS, "varp.sym", required=True)
        self.assertEqual(MUSICMULTI_VARPS, [varps[f"musicmulti_{i}"] for i in range(1, 29)])
